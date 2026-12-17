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
    RoomUnit,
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
        "unit",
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
            "reference", "guest_name", "email", "phone_number", "nid_passport", "room", "unit",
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
    sbadmin_list_display = ('reference', 'name', 'package', 'status', 'payment_status', 'created_at')
    fieldsets = ((None, {"fields": ('active', 'package', 'name', 'phone_number', 'email', 'payment_method', 'user', 'reference', 'status', 'payment_status', 'special_requests')}),)


@admin.register(TableBooking, site=sb_admin_site)
class TableBookingSBAdmin(SBAdmin):
    model = TableBooking
    sbadmin_list_display = ('name', 'email', 'date', 'time', 'guests', 'status')
    fieldsets = ((None, {"fields": ('active', 'name', 'email', 'phone_number', 'date', 'time', 'guests', 'occasion', 'message', 'status')}),)


@admin.register(RoomUnit, site=sb_admin_site)
class RoomUnitSBAdmin(SBAdmin):
    model = RoomUnit
    sbadmin_list_display = ("number", "room", "floor", "status", "active")
    sbadmin_list_filter = ("status", "floor", "room")
    search_fields = ("number",)
    fieldsets = ((None, {"fields": ("room", "number", "floor", "status", "active")}),)


@admin.register(Room, site=sb_admin_site)
class RoomSBAdmin(SBAdmin):
    model = Room
    sbadmin_list_display = ('room_name', 'room_price', 'max_person', 'room_size', 'room_category', 'active')
    fieldsets = ((None, {"fields": ('active', 'room_name', 'room_price', 'max_person', 'room_size', 'room_desc', 'room_category', 'room_bed', 'bed_type', 'bathroom_type', 'whats_included', 'room_image')}),)
    search_fields = ("room_name",)


@admin.register(Room_category, site=sb_admin_site)
class RoomCategorySBAdmin(SBAdmin):
    model = Room_category
    sbadmin_list_display = ('name', 'active')
    fieldsets = ((None, {"fields": ('active', 'name', 'desc')}),)


@admin.register(Room_view, site=sb_admin_site)
class RoomViewSBAdmin(SBAdmin):
    model = Room_view
    sbadmin_list_display = ('name', 'active')
    fieldsets = ((None, {"fields": ('active', 'name', 'desc')}),)


@admin.register(RoomAmenity, site=sb_admin_site)
class RoomAmenitySBAdmin(SBAdmin):
    model = RoomAmenity
    sbadmin_list_display = ('name', 'active')
    fieldsets = ((None, {"fields": ('active', 'name')}),)


@admin.register(Package, site=sb_admin_site)
class PackageSBAdmin(SBAdmin):
    model = Package
    sbadmin_list_display = ('name', 'room', 'price', 'valid_from', 'valid_to', 'active')
    fieldsets = ((None, {"fields": ('active', 'name', 'room', 'price', 'description', 'valid_from', 'valid_to', 'terms', 'package_image')}),)


@admin.register(PromoCode, site=sb_admin_site)
class PromoCodeSBAdmin(SBAdmin):
    model = PromoCode
    sbadmin_list_display = ('code', 'discount_percent', 'valid_from', 'valid_to', 'active')
    fieldsets = ((None, {"fields": ('active', 'code', 'discount_percent', 'valid_from', 'valid_to', 'max_uses')}),)


@admin.register(Review, site=sb_admin_site)
class ReviewSBAdmin(SBAdmin):
    model = Review
    sbadmin_list_display = ('guest_name', 'room', 'rating', 'created_at', 'active')
    fieldsets = ((None, {"fields": ('active', 'room', 'user', 'guest_name', 'rating', 'text')}),)


@admin.register(Guest, site=sb_admin_site)
class GuestSBAdmin(SBAdmin):
    model = Guest
    sbadmin_list_display = ('guest_name', 'phone_number', 'date_of_birth')
    fieldsets = ((None, {"fields": ('active', 'guest_name', 'phone_number', 'date_of_birth', 'nid_number', 'passport', 'permanent_address', 'post_code')}),)


@admin.register(Lead, site=sb_admin_site)
class LeadSBAdmin(SBAdmin):
    model = Lead
    sbadmin_list_display = ('name', 'email', 'event_type', 'start_date', 'end_date', 'status')
    fieldsets = ((None, {"fields": ('active', 'name', 'email', 'phone_number', 'event_type', 'start_date', 'end_date', 'adult_member', 'child', 'rooms_needed', 'message', 'status')}),)


@admin.register(BlogPost, site=sb_admin_site)
class BlogPostSBAdmin(SBAdmin):
    model = BlogPost
    sbadmin_list_display = ('title', 'category', 'published', 'created_at')
    fieldsets = ((None, {"fields": ('active', 'title', 'slug', 'category', 'excerpt', 'body', 'image', 'published')}),)


@admin.register(Event, site=sb_admin_site)
class EventSBAdmin(SBAdmin):
    model = Event
    sbadmin_list_display = ('title', 'category', 'start_date', 'end_date', 'published')
    fieldsets = ((None, {"fields": ('active', 'title', 'slug', 'category', 'start_date', 'end_date', 'time_text', 'location_text', 'excerpt', 'body', 'image', 'published')}),)


@admin.register(HeroSlide, site=sb_admin_site)
class HeroSlideSBAdmin(SBAdmin):
    model = HeroSlide
    sbadmin_list_display = ('heading', 'order', 'active')
    fieldsets = ((None, {"fields": ('heading', 'subheading', 'image', 'image_url', 'order', 'active')}),)


@admin.register(GalleryPhoto, site=sb_admin_site)
class GalleryPhotoSBAdmin(SBAdmin):
    model = GalleryPhoto
    sbadmin_list_display = ('title', 'order', 'active')
    fieldsets = ((None, {"fields": ('title', 'caption', 'image', 'image_url', 'order', 'active')}),)


@admin.register(SiteSettings, site=sb_admin_site)
class SiteSettingsSBAdmin(SBAdmin):
    model = SiteSettings
    sbadmin_list_display = ('hotel_name', 'phone', 'email')
    fieldsets = ((None, {"fields": ('active', 'hotel_name', 'address', 'phone', 'email', 'check_in_time', 'check_out_time')}),)
