"""SmartBase Admin registrations (served at /admin/)."""
from django.contrib import admin
from django.utils.html import format_html, format_html_join
from django_smartbase_admin.admin.admin_base import SBAdmin
from django_smartbase_admin.admin.site import sb_admin_site

from .models import (
    BlogPost,
    Booking,
    Event,
    GalleryPhoto,
    Guest,
    HeroSlide,
    Lead,
    Package,
    Package_Booking,
    PromoCode,
    Review,
    Room,
    RoomAmenity,
    Room_category,
    Room_view,
    SiteSettings,
    TableBooking,
)


@admin.register(Booking, site=sb_admin_site)
class BookingSBAdmin(SBAdmin):
    model = Booking
    sbadmin_list_display = (
        "reference",
        "guest_name",
        "visits",
        "room",
        "start_date",
        "end_date",
        "status",
        "payment_status",
        "quick_actions",
    )
    readonly_fields = ("guest_history", "reference")
    fieldsets = (
        (None, {"fields": (
            "reference", "guest_name", "email", "phone_number", "room",
            "start_date", "end_date", "status", "payment_status",
            "payment_method", "discount_rate", "promo_code",
            "special_requests", "user",
        )}),
        ("Guest history", {"fields": ("guest_history",)}),
    )
    sbadmin_list_filter = ("status", "payment_status", "payment_method", "room")
    search_fields = ("reference", "guest_name", "email", "phone_number")
    ordering = ("-start_date",)

    @admin.display(description="Visits", ordering="email")
    def visits(self, obj_id, email):
        if not email:
            return 1
        return Booking.objects.filter(email=email).count()

    @admin.display(description="Quick actions", ordering="status")
    def quick_actions(self, obj_id, status):
        booking = Booking.objects.filter(pk=obj_id).only(
            "status", "payment_status").first()
        if booking is None:
            return ""
        links = []
        if booking.status != Booking.STATUS_CONFIRMED:
            links.append(("confirm", "Confirm"))
        else:
            links.append(("cancel", "Cancel"))
        if booking.payment_status != Booking.PAYMENT_PAID:
            links.append(("mark-paid", "Mark paid"))
        else:
            links.append(("mark-unpaid", "Mark unpaid"))
        return format_html_join(
            " · ",
            '<a href="/admin/booking-actions/{}/{}/">{}</a>',
            ((obj_id, action, label) for action, label in links),
        )

    @admin.display(description="Guest history (same email)")
    def guest_history(self, obj):
        if not obj.pk or not obj.email:
            return "No email on this booking."
        past = (
            Booking.objects.filter(email=obj.email)
            .exclude(pk=obj.pk)
            .select_related("room")
            .order_by("-start_date")
        )
        if not past.exists():
            return "First booking from this guest."
        rows = format_html_join(
            "",
            "<li>{} · {} · {} → {} · {} · {}</li>",
            (
                (b.reference or "-", b.room.room_name, b.start_date,
                 b.end_date, b.status, b.payment_status)
                for b in past
            ),
        )
        return format_html("<ul style='margin:0;padding-left:18px'>{}</ul>", rows)


@admin.register(Package_Booking, site=sb_admin_site)
class PackageBookingSBAdmin(SBAdmin):
    model = Package_Booking


@admin.register(TableBooking, site=sb_admin_site)
class TableBookingSBAdmin(SBAdmin):
    model = TableBooking


@admin.register(Room, site=sb_admin_site)
class RoomSBAdmin(SBAdmin):
    model = Room
    search_fields = ("room_name",)


@admin.register(Room_category, site=sb_admin_site)
class RoomCategorySBAdmin(SBAdmin):
    model = Room_category


@admin.register(Room_view, site=sb_admin_site)
class RoomViewSBAdmin(SBAdmin):
    model = Room_view


@admin.register(RoomAmenity, site=sb_admin_site)
class RoomAmenitySBAdmin(SBAdmin):
    model = RoomAmenity


@admin.register(Package, site=sb_admin_site)
class PackageSBAdmin(SBAdmin):
    model = Package


@admin.register(PromoCode, site=sb_admin_site)
class PromoCodeSBAdmin(SBAdmin):
    model = PromoCode


@admin.register(Review, site=sb_admin_site)
class ReviewSBAdmin(SBAdmin):
    model = Review


@admin.register(Guest, site=sb_admin_site)
class GuestSBAdmin(SBAdmin):
    model = Guest


@admin.register(Lead, site=sb_admin_site)
class LeadSBAdmin(SBAdmin):
    model = Lead


@admin.register(BlogPost, site=sb_admin_site)
class BlogPostSBAdmin(SBAdmin):
    model = BlogPost


@admin.register(Event, site=sb_admin_site)
class EventSBAdmin(SBAdmin):
    model = Event


@admin.register(HeroSlide, site=sb_admin_site)
class HeroSlideSBAdmin(SBAdmin):
    model = HeroSlide


@admin.register(GalleryPhoto, site=sb_admin_site)
class GalleryPhotoSBAdmin(SBAdmin):
    model = GalleryPhoto


@admin.register(SiteSettings, site=sb_admin_site)
class SiteSettingsSBAdmin(SBAdmin):
    model = SiteSettings
