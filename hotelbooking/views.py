import calendar as calendar_module
import logging

import stripe
from django.conf import settings
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import render, get_object_or_404
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from datetime import datetime, date, timedelta
from django.contrib import messages
from django.views import View
from django.views.generic import TemplateView, ListView, CreateView, DetailView
from django.core.files.storage import default_storage
from .models import Room, Package, Booking, Room_category, Room_view, RoomAmenity, Package_Booking, Review, BlogPost, TableBooking, Event, HeroSlide, GalleryPhoto
from .pricing import member_discount_for, discounted_price, stay_total
from .availability import inventory_available
from .models import SiteSettings
from django.db.models import Q, Avg
from .form import BookingForm, PackageBookingForm, ContactForm, ChangeDatesForm, ReviewForm, FindBookingForm, LeadForm, TableBookingForm
from .emails import (
    send_booking_confirmation,
    send_package_booking_confirmation,
    send_booking_cancellation,
    send_package_booking_cancellation,
    send_booking_dates_changed,
)
from .payments import (
    stripe_configured,
    create_checkout_session,
    mark_booking_paid,
    stripe_get,
)

logger = logging.getLogger(__name__)
from django.shortcuts import redirect
from django.contrib.auth.mixins import LoginRequiredMixin
from decimal import Decimal
from django.views.generic import FormView
from django.urls import reverse_lazy
# Create your views here.


class HomeTemplate(TemplateView):
    all_rooms = Room.objects.all().filter(active=True)[:3]
    template_name = "hotelbooking/index.html"
    extra_context = {"rooms": all_rooms}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["testimonials"] = (
            Review.objects.select_related("room")
            .order_by("-created_at", "-id")[:5]
        )
        context["room_categories"] = Room_category.objects.all()
        context["adults"] = 2
        context["children"] = 0
        context["latest_posts"] = BlogPost.objects.filter(published=True)[:4]
        # Hero slideshow: only slides with a usable image. A slide with a
        # CDN link is always usable; an uploaded file can disappear when
        # the site is redeployed (the host's filesystem is ephemeral), and
        # a slide with a missing file would show as a broken hero — so
        # such slides are skipped and the template falls back to the
        # built-in slides when none remain.
        context["hero_slides"] = [
            slide
            for slide in HeroSlide.objects.filter(active=True).order_by(
                "order", "id"
            )
            if slide.image_url
            or (slide.image and default_storage.exists(slide.image.name))
        ]
        return context


def apply_room_filters(request, *querysets):
    """Filter room lists by the GET filters from the rooms page.

    Filters: max_price (per night), view, bed type, amenities (a room
    must have every checked amenity), and sort (price low to high or
    high to low). Bad values are ignored, never an error. Returns the
    filtered querysets plus the active filter values for the form.
    """
    from decimal import Decimal, InvalidOperation

    filters = {
        "max_price": "",
        "view": "",
        "bed_type": "",
        "amenities": [],
        "sort": "",
    }
    max_price = None
    raw_price = (request.GET.get("max_price") or "").strip()
    if raw_price:
        try:
            max_price = Decimal(raw_price)
            filters["max_price"] = raw_price
        except InvalidOperation:
            max_price = None
    view_id = None
    raw_view = (request.GET.get("view") or "").strip()
    if raw_view.isdigit() and Room_view.objects.filter(pk=int(raw_view)).exists():
        view_id = int(raw_view)
        filters["view"] = raw_view
    bed_type = (request.GET.get("bed_type") or "").strip()
    if bed_type in dict(Room.BED_TYPE_CHOICES):
        filters["bed_type"] = bed_type
    else:
        bed_type = ""
    amenity_ids = []
    for raw in request.GET.getlist("amenity"):
        if raw.isdigit() and RoomAmenity.objects.filter(pk=int(raw)).exists():
            amenity_ids.append(int(raw))
    filters["amenities"] = [str(a) for a in amenity_ids]
    sort = (request.GET.get("sort") or "").strip()
    if sort not in ("price", "-price"):
        sort = ""
    filters["sort"] = sort

    filtered = []
    for qs in querysets:
        if max_price is not None:
            qs = qs.filter(room_price__lte=max_price)
        if view_id:
            qs = qs.filter(room_view__id=view_id)
        if bed_type:
            qs = qs.filter(bed_type=bed_type)
        for amenity_id in amenity_ids:
            qs = qs.filter(amenities__id=amenity_id)
        if sort:
            qs = qs.order_by("room_price" if sort == "price" else "-room_price")
        filtered.append(qs.distinct())
    return (*filtered, filters)


class RoomsTemplate(View):
    def get(self, request):
        today = date.today()

        # Calculate tomorrow's date
        tomorrow = today + timedelta(days=1)

        # Categories with at least one physical room free tonight.
        available_rooms = Room.objects.filter(
            active=True,
            id__in=[
                room.id
                for room in Room.objects.filter(active=True)
                if inventory_available(room, today, tomorrow)
            ],
        )
        all_rooms = Room.objects.all().filter(active=True)
        available_rooms, all_rooms, filters = apply_room_filters(
            request, available_rooms, all_rooms
        )
        discount = member_discount_for(request.user)
        for room in list(available_rooms) + list(all_rooms):
            room.display_price = discounted_price(room.room_price, discount)
        template_name = "hotelbooking/rooms.html"
        context = {
            "rooms": available_rooms,
            "all_rooms": all_rooms,
            "room_categories": Room_category.objects.all(),
            "room_views": Room_view.objects.all(),
            "amenities": RoomAmenity.objects.all(),
            "filters": filters,
            "adults": 2,
            "children": 0,
        }
        return render(request, template_name, context)

    def post(self, request):
        start_date = request.POST.get("start_date")
        end_date = request.POST.get("end_date")
        if not start_date or not end_date:
            messages.error(
                request, "Please choose your check-in and check-out dates."
            )
            return redirect("hotelbooking:rooms")
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").date()
            end = datetime.strptime(end_date, "%Y-%m-%d").date()
        except ValueError:
            messages.error(request, "Please choose valid dates.")
            return redirect("hotelbooking:rooms")
        nights = (end - start).days
        if nights < 1:
            messages.error(
                request, "Check-out date must be after check-in date."
            )
            return redirect("hotelbooking:rooms")

        try:
            adults = max(1, min(6, int(request.POST.get("adults", 2))))
        except (TypeError, ValueError):
            adults = 2
        try:
            children = max(0, min(4, int(request.POST.get("children", 0))))
        except (TypeError, ValueError):
            children = 0
        guests = adults + children

        room_type = request.POST.get("room_type") or ""
        room_type_name = ""
        try:
            room_type_id = int(room_type) if room_type else None
        except ValueError:
            room_type_id = None
        if room_type_id:
            category = Room_category.objects.filter(pk=room_type_id).first()
            if category:
                room_type_name = category.name
            else:
                room_type_id = None

        # Categories with a free physical room for the whole period.
        available_rooms = Room.objects.filter(
            active=True, max_person__gte=guests,
            id__in=[
                room.id
                for room in Room.objects.filter(active=True)
                if inventory_available(room, start, end)
            ],
        )
        if room_type_id:
            available_rooms = available_rooms.filter(
                room_category_id=room_type_id
            )
        for room in available_rooms:
            room.stay_total = stay_total(
                room.room_price, nights, member_discount_for(request.user)
            )
            room.display_price = discounted_price(
                room.room_price, member_discount_for(request.user)
            )
        context = {
            "rooms": available_rooms,
            "start_date": start_date,
            "end_date": end_date,
            "nights": nights,
            "adults": adults,
            "children": children,
            "room_type": room_type,
            "room_type_name": room_type_name,
            "room_categories": Room_category.objects.all(),
        }
        return render(request, "hotelbooking/searchroom.html", context)


class PackageTemplate(ListView):
    template_name = "hotelbooking/package.html"
    context_object_name = "packages"

    def get_queryset(self):
        today = date.today()
        return (
            Package.objects.filter(active=True)
            .filter(Q(valid_from__isnull=True) | Q(valid_from__lte=today))
            .filter(Q(valid_to__isnull=True) | Q(valid_to__gte=today))
        )


class RoomDetails(TemplateView):

    def get(self, request, pk):
        room = Room.objects.get(id=pk)
        template_name = "hotelbooking/rooms-single.html"
        reviews = room.reviews.select_related("user").order_by("-created_at")
        average = reviews.aggregate(Avg("rating"))["rating__avg"]
        user_review = None
        if request.user.is_authenticated:
            user_review = reviews.filter(user=request.user).first()
        context = {
            "room": room,
            "reviews": reviews,
            "review_count": reviews.count(),
            "average_rating": round(average, 1) if average else None,
            "review_form": ReviewForm(instance=user_review),
            "user_review": user_review,
            "display_price": discounted_price(
                room.room_price, member_discount_for(request.user)
            ),
        }
        return render(request, template_name, context)


class AddReviewView(LoginRequiredMixin, View):
    def post(self, request, pk):
        room = Room.objects.get(id=pk)
        user_review = Review.objects.filter(
            room=room, user=request.user
        ).first()
        form = ReviewForm(request.POST, instance=user_review)
        if form.is_valid():
            review = form.save(commit=False)
            review.room = room
            review.user = request.user
            review.guest_name = request.user.username
            review.save()
            if user_review:
                messages.success(request, "Your review has been updated.")
            else:
                messages.success(request, "Thank you for your review!")
        else:
            messages.error(
                request, "Please choose a rating and write your review."
            )
        return redirect("hotelbooking:details-room", pk=pk)


class DeleteReviewView(LoginRequiredMixin, View):
    def post(self, request, pk):
        review = get_object_or_404(Review, pk=pk)
        if review.user != request.user and not request.user.is_staff:
            raise Http404("Review not found")
        room_pk = review.room.pk
        review.delete()
        messages.success(request, "Your review has been deleted.")
        return redirect("hotelbooking:details-room", pk=room_pk)


class PoliciesFaqView(TemplateView):
    template_name = "hotelbooking/policies_faq.html"


class CreateBookingRoom(View):
    def get(self, request, pk):
        room = Room.objects.get(id=pk)
        initial = {}
        if request.user.is_authenticated and request.user.email:
            initial["email"] = request.user.email
        form = BookingForm(
            initial=initial, stripe_available=stripe_configured()
        )
        template_name = "hotelbooking/createBooking.html"
        context = {
            "form": form,
            "id": pk,
            "room": room,
            "nightly_rate": discounted_price(
                room.room_price, member_discount_for(request.user)
            ),
            "member_rate_applied": request.user.is_authenticated,
        }
        return render(request, template_name, context)

    def post(self, request, pk):
        room = Room.objects.get(id=pk)
        form = BookingForm(
            request.POST,
            instance=Booking(room=room),
            stripe_available=stripe_configured(),
        )
        if form.is_valid() and not inventory_available(
            room, form.cleaned_data["start_date"], form.cleaned_data["end_date"]
        ):
            messages.error(
                request,
                f"Sorry, {room.room_name} is fully booked for those dates. "
                "Please choose different dates or another room type.",
            )
            return redirect("hotelbooking:rooms")
        if form.is_valid():
            booking = form.save(commit=False)
            # Guests book the category only; staff assign the room number
            # when they confirm, so the booking starts as pending.
            booking.status = Booking.STATUS_PENDING
            booking.unit = None
            if request.user.is_authenticated:
                booking.user = request.user
            member_rate = member_discount_for(request.user)
            promo = form.cleaned_data.get("promo_code")
            booking.discount_rate = member_rate
            discount_source = "member" if member_rate else None
            if promo:
                booking.promo_code = promo
                if promo.discount_rate > member_rate:
                    booking.discount_rate = promo.discount_rate
                    discount_source = "promo"
            booking.save()
            send_booking_confirmation(booking)
            nights = (
                form.cleaned_data["end_date"] - form.cleaned_data["start_date"]
            ).days
            total = booking.stay_total_amount()
            if (
                booking.payment_method == Booking.PAY_ONLINE
                and stripe_configured()
            ):
                try:
                    session = create_checkout_session(
                        request, booking, "room"
                    )
                    if getattr(session, "url", None):
                        request.session["guest_booking_ref"] = booking.reference
                        return redirect(session.url)
                except Exception:
                    logger.exception(
                        "Stripe Checkout failed for %s", booking.reference
                    )
                messages.warning(
                    request,
                    "Your booking request is received, but online payment could "
                    "not be started — please pay at the hotel or try again "
                    "from My Bookings.",
                )
            else:
                if discount_source == "promo":
                    discount_note = (
                        f" — promo code {promo.code} applied, "
                        f"{promo.discount_percent}% off"
                    )
                elif discount_source == "member":
                    discount_note = " — member rate applied, 10% off"
                else:
                    discount_note = ""
                settings_row = SiteSettings.load()
                pay_note = ""
                if booking.payment_method == Booking.PAY_BKASH and settings_row.bkash_number:
                    pay_note = f" Please send payment to bKash {settings_row.bkash_number} and keep the transaction ID."
                elif booking.payment_method == Booking.PAY_NAGAD and settings_row.nagad_number:
                    pay_note = f" Please send payment to Nagad {settings_row.nagad_number} and keep the transaction ID."
                messages.success(
                    request,
                    f"Your booking request for {room.room_name} is received for "
                    f"{form.cleaned_data['start_date']} to "
                    f"{form.cleaned_data['end_date']} ({nights} night"
                    f"{'s' if nights != 1 else ''}, total ৳{booking.grand_total} "
                    f"including VAT and service charge{discount_note}). "
                    f"Your booking reference is {booking.reference}. "
                    "Our staff will confirm your booking and assign your "
                    f"room number shortly.{pay_note}",
                )
            if request.user.is_authenticated:
                return redirect("hotelbooking:rooms")
            request.session["guest_booking_ref"] = booking.reference
            return redirect(
                "hotelbooking:guest-booking-detail",
                reference=booking.reference,
            )
        template_name = "hotelbooking/createBooking.html"
        context = {
            "form": form,
            "id": pk,
            "room": room,
            "nightly_rate": discounted_price(
                room.room_price, member_discount_for(request.user)
            ),
            "member_rate_applied": request.user.is_authenticated,
        }
        return render(request, template_name, context)


class PackageBookingCreateView(View):
    def get(self, request, pk):
        package = Package.objects.get(id=pk)
        if not package.is_current:
            messages.error(
                request, "This package is no longer available."
            )
            return redirect("hotelbooking:packages")
        initial = {}
        if request.user.is_authenticated and request.user.email:
            initial["email"] = request.user.email
        form = PackageBookingForm(
            initial=initial, stripe_available=stripe_configured()
        )
        template_name = "hotelbooking/create_package_booking.html"
        context = {"form": form, "id": pk, "package": package}
        return render(request, template_name, context)

    def post(self, request, pk):
        package = Package.objects.get(id=pk)
        if not package.is_current:
            messages.error(
                request, "This package is no longer available."
            )
            return redirect("hotelbooking:packages")
        form = PackageBookingForm(
            request.POST,
            instance=Package_Booking(package=package),
            stripe_available=stripe_configured(),
        )
        if form.is_valid():
            package_booking = form.save(commit=False)
            if request.user.is_authenticated:
                package_booking.user = request.user
            package_booking.save()
            send_package_booking_confirmation(package_booking)
            if (
                package_booking.payment_method == Package_Booking.PAY_ONLINE
                and stripe_configured()
            ):
                try:
                    session = create_checkout_session(
                        request, package_booking, "package"
                    )
                    if getattr(session, "url", None):
                        request.session["guest_booking_ref"] = (
                            package_booking.reference
                        )
                        return redirect(session.url)
                except Exception:
                    logger.exception(
                        "Stripe Checkout failed for %s",
                        package_booking.reference,
                    )
                messages.warning(
                    request,
                    "Your booking request is received, but online payment could "
                    "not be started — please pay at the hotel or try again "
                    "from My Bookings.",
                )
            else:
                messages.success(
                    request,
                    f"Your booking for the {package.name} package is confirmed. "
                    f"Your booking reference is {package_booking.reference}. "
                    "Our team will call you for confirmation.",
                )
            if request.user.is_authenticated:
                return redirect("hotelbooking:packages")
            request.session["guest_booking_ref"] = package_booking.reference
            return redirect(
                "hotelbooking:guest-booking-detail",
                reference=package_booking.reference,
            )
        template_name = "hotelbooking/create_package_booking.html"
        context = {"form": form, "id": pk, "package": package}
        return render(request, template_name, context)


class MyBookingsView(LoginRequiredMixin, TemplateView):
    template_name = "hotelbooking/my_bookings.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        room_bookings = (
            Booking.objects.filter(user=self.request.user)
            .select_related("room")
            .order_by("-created_at")
        )
        # nights / stay_total now come from Booking properties.
        package_bookings = (
            Package_Booking.objects.filter(user=self.request.user)
            .select_related("package")
            .order_by("-created_at")
        )
        context["room_bookings"] = room_bookings
        context["package_bookings"] = package_bookings
        context["stripe_configured"] = stripe_configured()
        return context


class BookingInvoiceView(View):
    """Download the PDF invoice for a room booking.

    The guest sees their own booking only: signed-in owners and staff
    get it directly, guests get it after verifying the booking through
    Find Booking (the session holds their reference). Everyone else
    gets a 404, which does not reveal whether the reference exists.
    """

    def get(self, request, reference):
        booking = get_object_or_404(Booking, reference=reference)
        allowed = False
        if request.user.is_authenticated and (
            request.user.is_staff or booking.user == request.user
        ):
            allowed = True
        elif request.session.get("guest_booking_ref") == reference:
            allowed = True
        if not allowed:
            raise Http404("Booking not found")
        from .invoices import invoice_pdf
        from .models import SiteSettings

        pdf = invoice_pdf(booking, SiteSettings.get_settings())
        response = HttpResponse(pdf, content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="invoice-{booking.reference}.pdf"'
        )
        return response


class PayNowView(LoginRequiredMixin, View):
    def post(self, request, kind, reference):
        if kind not in ("room", "package"):
            raise Http404("Unknown booking type")
        if not stripe_configured():
            messages.error(request, "Online payment is not set up yet.")
            return redirect("hotelbooking:my-bookings")
        model = Booking if kind == "room" else Package_Booking
        booking = get_object_or_404(model, reference=reference, user=request.user)
        if booking.status != model.STATUS_CONFIRMED:
            messages.error(request, "Only confirmed bookings can be paid.")
            return redirect("hotelbooking:my-bookings")
        if booking.payment_status == model.PAYMENT_PAID:
            messages.info(
                request, f"Booking {booking.reference} is already paid."
            )
            return redirect("hotelbooking:my-bookings")
        try:
            session = create_checkout_session(request, booking, kind)
        except Exception:
            logger.exception("Stripe Checkout failed for %s", booking.reference)
            messages.error(
                request, "Could not start the payment. Please try again."
            )
            return redirect("hotelbooking:my-bookings")
        if not getattr(session, "url", None):
            messages.error(
                request, "Could not start the payment. Please try again."
            )
            return redirect("hotelbooking:my-bookings")
        return redirect(session.url)


class PaymentSuccessView(LoginRequiredMixin, View):
    def get(self, request):
        session_id = request.GET.get("session_id")
        if session_id and stripe_configured():
            try:
                stripe.api_key = settings.STRIPE_SECRET_KEY
                session = stripe.checkout.Session.retrieve(session_id)
                if session.payment_status == "paid":
                    booking = mark_booking_paid(session)
                    if booking:
                        messages.success(
                            request,
                            f"Payment received for booking "
                            f"{booking.reference}. Thank you!",
                        )
                        return redirect("hotelbooking:my-bookings")
            except Exception:
                logger.exception("Payment success check failed")
        messages.info(
            request,
            "Thanks for your payment. If it was completed, your booking "
            "will show as paid shortly.",
        )
        return redirect("hotelbooking:my-bookings")


class PaymentCancelView(LoginRequiredMixin, View):
    def get(self, request):
        messages.info(
            request,
            "Payment cancelled. Your booking is still confirmed — you can "
            "pay any time from My Bookings.",
        )
        return redirect("hotelbooking:my-bookings")


@method_decorator(csrf_exempt, name="dispatch")
class StripeWebhookView(View):
    def post(self, request):
        if not settings.STRIPE_WEBHOOK_SECRET:
            return HttpResponseBadRequest("webhook not configured")
        payload = request.body
        sig_header = request.META.get("HTTP_STRIPE_SIGNATURE", "")
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
            )
        except (ValueError, stripe.error.SignatureVerificationError):
            return HttpResponseBadRequest("invalid signature")
        if event["type"] == "checkout.session.completed":
            session = event["data"]["object"]
            if stripe_get(session, "payment_status") == "paid":
                mark_booking_paid(session)
        return HttpResponse(status=200)


class CancelRoomBookingView(LoginRequiredMixin, View):
    def get(self, request, reference):
        booking = get_object_or_404(
            Booking, reference=reference, user=request.user
        )
        if booking.status == Booking.STATUS_CANCELLED:
            messages.info(
                request, f"Booking {booking.reference} is already cancelled."
            )
            return redirect("hotelbooking:my-bookings")
        if booking.start_date - date.today() < timedelta(days=2):
            messages.error(
                request,
                "This booking can no longer be cancelled online. Free "
                "cancellation ends 2 days before check-in — please contact us.",
            )
            return redirect("hotelbooking:my-bookings")
        # nights / stay_total now come from Booking properties.
        template_name = "hotelbooking/confirm_cancel.html"
        context = {"booking": booking, "kind": "room"}
        return render(request, template_name, context)

    def post(self, request, reference):
        booking = get_object_or_404(
            Booking, reference=reference, user=request.user
        )
        if booking.status == Booking.STATUS_CANCELLED:
            messages.info(
                request, f"Booking {booking.reference} is already cancelled."
            )
        elif booking.start_date - date.today() < timedelta(days=2):
            messages.error(
                request,
                "This booking can no longer be cancelled online. Free "
                "cancellation ends 2 days before check-in — please contact us.",
            )
        else:
            booking.status = Booking.STATUS_CANCELLED
            booking.save()
            send_booking_cancellation(booking)
            messages.success(
                request, f"Booking {booking.reference} has been cancelled."
            )
        return redirect("hotelbooking:my-bookings")


class CancelPackageBookingView(LoginRequiredMixin, View):
    def get(self, request, reference):
        booking = get_object_or_404(
            Package_Booking, reference=reference, user=request.user
        )
        if booking.status == Package_Booking.STATUS_CANCELLED:
            messages.info(
                request, f"Booking {booking.reference} is already cancelled."
            )
            return redirect("hotelbooking:my-bookings")
        template_name = "hotelbooking/confirm_cancel.html"
        context = {"booking": booking, "kind": "package"}
        return render(request, template_name, context)

    def post(self, request, reference):
        booking = get_object_or_404(
            Package_Booking, reference=reference, user=request.user
        )
        if booking.status == Package_Booking.STATUS_CANCELLED:
            messages.info(
                request, f"Booking {booking.reference} is already cancelled."
            )
        else:
            booking.status = Package_Booking.STATUS_CANCELLED
            booking.save()
            send_package_booking_cancellation(booking)
            messages.success(
                request, f"Booking {booking.reference} has been cancelled."
            )
        return redirect("hotelbooking:my-bookings")


class ChangeBookingDatesView(LoginRequiredMixin, View):
    def get(self, request, reference):
        booking = get_object_or_404(
            Booking, reference=reference, user=request.user
        )
        if booking.status != Booking.STATUS_CONFIRMED:
            messages.error(request, "Only confirmed bookings can be changed.")
            return redirect("hotelbooking:my-bookings")
        if booking.start_date <= date.today():
            messages.error(request, "This stay has already started.")
            return redirect("hotelbooking:my-bookings")
        form = ChangeDatesForm(instance=booking)
        template_name = "hotelbooking/change_dates.html"
        context = {"form": form, "booking": booking}
        return render(request, template_name, context)

    def post(self, request, reference):
        booking = get_object_or_404(
            Booking, reference=reference, user=request.user
        )
        if booking.status != Booking.STATUS_CONFIRMED:
            messages.error(request, "Only confirmed bookings can be changed.")
            return redirect("hotelbooking:my-bookings")
        if booking.start_date <= date.today():
            messages.error(request, "This stay has already started.")
            return redirect("hotelbooking:my-bookings")
        form = ChangeDatesForm(request.POST, instance=booking)
        if form.is_valid():
            start_date = form.cleaned_data["start_date"]
            end_date = form.cleaned_data["end_date"]
            clash = (
                Booking.objects.filter(
                    room=booking.room,
                    status=Booking.STATUS_CONFIRMED,
                    start_date__lt=end_date,
                    end_date__gt=start_date,
                )
                .exclude(pk=booking.pk)
                .exists()
            )
            if clash:
                form.add_error(None, "This room is not available for those dates.")
            else:
                form.save()
                send_booking_dates_changed(booking)
                nights = (end_date - start_date).days
                total = booking.stay_total_amount()
                messages.success(
                    request,
                    f"Booking {booking.reference} moved to {start_date} - "
                    f"{end_date} ({nights} night"
                    f"{'s' if nights != 1 else ''}, total ${total}).",
                )
                return redirect("hotelbooking:my-bookings")
        template_name = "hotelbooking/change_dates.html"
        context = {"form": form, "booking": booking}
        return render(request, template_name, context)


class RestaurantsTemplateView(View):
    template_name = "hotelbooking/restaurants/main.html"

    def get(self, request):
        context = {"form": TableBookingForm()}
        return render(request, self.template_name, context)

    def post(self, request):
        form = TableBookingForm(request.POST)
        if form.is_valid():
            booking = form.save()
            messages.success(
                request,
                f"Your table for {booking.guests} on "
                f"{booking.date.strftime('%B %d, %Y')} at "
                f"{booking.time.strftime('%I:%M %p')} is requested. "
                "Our team will confirm it by email shortly.",
            )
            return redirect("hotelbooking:restaurants_home")
        context = {"form": form}
        return render(request, self.template_name, context)


class WhatsIncludedView(TemplateView):
    template_name = "hotelbooking/whats_included.html"

class AboutUsTemplateView(TemplateView):
    template_name = "hotelbooking/about/main.html"
    

class BlogTemplateView(ListView):
    model = BlogPost
    template_name = "hotelbooking/blog/main.html"
    context_object_name = "posts"

    def get_queryset(self):
        return BlogPost.objects.filter(published=True)


class BlogDetailView(DetailView):
    model = BlogPost
    template_name = "hotelbooking/blog/detail.html"
    context_object_name = "post"

    def get_queryset(self):
        return BlogPost.objects.filter(published=True)


class EventListView(ListView):
    model = Event
    template_name = "hotelbooking/events/main.html"
    context_object_name = "events"

    def get_queryset(self):
        # Upcoming events only: still running today or starting later.
        today = date.today()
        return Event.objects.filter(
            Q(end_date__gte=today) | Q(end_date__isnull=True, start_date__gte=today),
            published=True,
        ).order_by("start_date")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = date.today()
        try:
            year = int(self.request.GET.get("year", today.year))
            month = int(self.request.GET.get("month", today.month))
            first_day = date(year, month, 1)
        except ValueError:
            first_day = date(today.year, today.month, 1)
            year, month = first_day.year, first_day.month
        days_in_month = calendar_module.monthrange(year, month)[1]
        last_day = date(year, month, days_in_month)
        prev_month = first_day - timedelta(days=1)
        next_month = last_day + timedelta(days=1)

        # Events overlapping the viewed month (multi-day events appear
        # on every day they run).
        month_events = Event.objects.filter(
            Q(end_date__gte=first_day)
            | Q(end_date__isnull=True, start_date__gte=first_day),
            start_date__lte=last_day,
            published=True,
        ).order_by("start_date")
        by_day = {}
        for event in month_events:
            end = event.end_date or event.start_date
            day = max(event.start_date, first_day)
            last = min(end, last_day)
            while day <= last:
                by_day.setdefault(day, []).append(event)
                day += timedelta(days=1)

        # Sunday-first grid: pad the first week, then chunk into weeks.
        # Each cell is None (padding) or {"day": date, "events": [...]}.
        cells = [None] * ((first_day.weekday() + 1) % 7)
        cells += [
            {"day": date(year, month, day), "events": by_day.get(date(year, month, day), [])}
            for day in range(1, days_in_month + 1)
        ]
        while len(cells) % 7:
            cells.append(None)
        weeks = [cells[i : i + 7] for i in range(0, len(cells), 7)]

        context.update(
            {
                "cal_year": year,
                "cal_month": month,
                "cal_month_name": calendar_module.month_name[month],
                "cal_today": today,
                "cal_weeks": weeks,
                "cal_prev_year": prev_month.year,
                "cal_prev_month": prev_month.month,
                "cal_next_year": next_month.year,
                "cal_next_month": next_month.month,
            }
        )
        return context


class EventDetailView(DetailView):
    model = Event
    template_name = "hotelbooking/events/detail.html"
    context_object_name = "event"

    def get_queryset(self):
        return Event.objects.filter(published=True)


class GalleryView(ListView):
    model = GalleryPhoto
    template_name = "hotelbooking/gallery.html"
    context_object_name = "photos"

    def get_queryset(self):
        # Only photos with a usable image: a CDN link always works, an
        # uploaded file can disappear when the site is redeployed.
        return [
            photo
            for photo in GalleryPhoto.objects.filter(active=True).order_by(
                "order", "id"
            )
            if photo.image_url
            or (photo.image and default_storage.exists(photo.image.name))
        ]

class ContactFormView(View):
    template_name = "hotelbooking/contact/main.html"

    def get(self, request):
        context = {"form": ContactForm(), "lead_form": LeadForm()}
        return render(request, self.template_name, context)

    def post(self, request):
        if request.POST.get("form_kind") == "group":
            lead_form = LeadForm(request.POST)
            if lead_form.is_valid():
                lead_form.save()
                messages.success(
                    request,
                    "Thank you — your group enquiry has been received. "
                    "Our team will get back to you within one business day.",
                )
                return redirect("hotelbooking:contact-us")
            context = {"form": ContactForm(), "lead_form": lead_form}
            return render(request, self.template_name, context)
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Thank you for your message. Our team will get back to you soon.",
            )
            return redirect("hotelbooking:home")
        context = {"form": form, "lead_form": LeadForm()}
        return render(request, self.template_name, context)

    

def _find_booking_by_reference(reference):
    """Return ("room", booking) or ("package", booking) for a reference,
    or (None, None) when nothing matches."""
    booking = Booking.objects.filter(reference=reference).first()
    if booking:
        return "room", booking
    booking = Package_Booking.objects.filter(reference=reference).first()
    if booking:
        return "package", booking
    return None, None


def _guest_can_access(request, booking):
    """A booking may be viewed when the visitor verified it through the
    find-my-booking lookup (session holds the reference), owns it, or is
    staff."""
    if request.session.get("guest_booking_ref") == booking.reference:
        return True
    if request.user.is_authenticated and (
        booking.user == request.user or request.user.is_staff
    ):
        return True
    return False


class FindBookingView(View):
    def get(self, request):
        form = FindBookingForm()
        return render(
            request, "hotelbooking/find_booking.html", {"form": form}
        )

    def post(self, request):
        form = FindBookingForm(request.POST)
        if form.is_valid():
            reference = form.cleaned_data["reference"].strip().upper()
            email = form.cleaned_data["email"].strip().lower()
            _kind, booking = _find_booking_by_reference(reference)
            if booking and booking.contact_email.lower() == email:
                request.session["guest_booking_ref"] = booking.reference
                return redirect(
                    "hotelbooking:guest-booking-detail",
                    reference=booking.reference,
                )
            messages.error(
                request,
                "No booking found with that reference and email. Please "
                "check both and try again.",
            )
        return render(
            request, "hotelbooking/find_booking.html", {"form": form}
        )


class GuestBookingDetailView(View):
    def get(self, request, reference):
        kind, booking = _find_booking_by_reference(reference)
        if not booking:
            raise Http404("Booking not found")
        if not _guest_can_access(request, booking):
            messages.error(
                request,
                "Please enter your booking reference and email to view "
                "this booking.",
            )
            return redirect("hotelbooking:find-booking")
        # nights / stay_total now come from Booking properties.
        context = {
            "booking": booking,
            "kind": kind,
            "stripe_configured": stripe_configured(),
        }
        return render(
            request, "hotelbooking/guest_booking_detail.html", context
        )


class GuestCancelBookingView(View):
    def get(self, request, reference):
        kind, booking = _find_booking_by_reference(reference)
        if not booking:
            raise Http404("Booking not found")
        if not _guest_can_access(request, booking):
            messages.error(
                request,
                "Please enter your booking reference and email to view "
                "this booking.",
            )
            return redirect("hotelbooking:find-booking")
        if booking.status == Booking.STATUS_CANCELLED:
            messages.info(
                request, f"Booking {booking.reference} is already cancelled."
            )
            return redirect(
                "hotelbooking:guest-booking-detail", reference=reference
            )
        if kind == "room" and booking.start_date - date.today() < timedelta(
            days=2
        ):
            messages.error(
                request,
                "This booking can no longer be cancelled online. Free "
                "cancellation ends 2 days before check-in — please contact us.",
            )
            return redirect(
                "hotelbooking:guest-booking-detail", reference=reference
            )
        # nights / stay_total now come from Booking properties.
        context = {
            "booking": booking,
            "kind": kind,
            "back_url": reverse(
                "hotelbooking:guest-booking-detail", args=[reference]
            ),
        }
        return render(request, "hotelbooking/confirm_cancel.html", context)

    def post(self, request, reference):
        kind, booking = _find_booking_by_reference(reference)
        if not booking:
            raise Http404("Booking not found")
        if not _guest_can_access(request, booking):
            messages.error(
                request,
                "Please enter your booking reference and email to view "
                "this booking.",
            )
            return redirect("hotelbooking:find-booking")
        if booking.status == Booking.STATUS_CANCELLED:
            messages.info(
                request, f"Booking {booking.reference} is already cancelled."
            )
        elif kind == "room" and booking.start_date - date.today() < timedelta(
            days=2
        ):
            messages.error(
                request,
                "This booking can no longer be cancelled online. Free "
                "cancellation ends 2 days before check-in — please contact us.",
            )
        else:
            booking.status = Booking.STATUS_CANCELLED
            booking.save()
            if kind == "room":
                send_booking_cancellation(booking)
            else:
                send_package_booking_cancellation(booking)
            messages.success(
                request, f"Booking {booking.reference} has been cancelled."
            )
        return redirect(
            "hotelbooking:guest-booking-detail", reference=reference
        )


class GuestPayView(View):
    def post(self, request, reference):
        kind, booking = _find_booking_by_reference(reference)
        if not booking:
            raise Http404("Booking not found")
        if not _guest_can_access(request, booking):
            messages.error(
                request,
                "Please enter your booking reference and email to view "
                "this booking.",
            )
            return redirect("hotelbooking:find-booking")
        if booking.status != Booking.STATUS_CONFIRMED:
            messages.error(request, "This booking cannot be paid.")
            return redirect(
                "hotelbooking:guest-booking-detail", reference=reference
            )
        if booking.payment_status == Booking.PAYMENT_PAID:
            messages.info(request, "This booking is already paid.")
            return redirect(
                "hotelbooking:guest-booking-detail", reference=reference
            )
        if not stripe_configured():
            messages.error(
                request,
                "Online payment is not set up yet — please pay at the hotel.",
            )
            return redirect(
                "hotelbooking:guest-booking-detail", reference=reference
            )
        try:
            session = create_checkout_session(request, booking, kind)
        except Exception:
            logger.exception("Stripe Checkout failed for %s", reference)
            messages.error(
                request, "Could not start the payment. Please try again."
            )
            return redirect(
                "hotelbooking:guest-booking-detail", reference=reference
            )
        if not getattr(session, "url", None):
            messages.error(
                request, "Could not start the payment. Please try again."
            )
            return redirect(
                "hotelbooking:guest-booking-detail", reference=reference
            )
        return redirect(session.url)
