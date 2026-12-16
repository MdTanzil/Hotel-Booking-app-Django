"""SmartBase Admin registrations (served at /sb-admin/)."""
from django.contrib import admin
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
        "room",
        "start_date",
        "end_date",
        "status",
        "payment_status",
        "payment_method",
    )
    sbadmin_list_filter = ("status", "payment_status", "payment_method", "room")
    search_fields = ("reference", "guest_name", "email", "phone_number")
    ordering = ("-start_date",)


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
