"""SmartBase Admin configuration with a bookings calendar dashboard."""
import calendar as calendar_module
from datetime import date, timedelta

from django.utils import timezone
from django_smartbase_admin.engine.configuration import (
    SBAdminConfigurationBase,
    SBAdminRoleConfiguration,
)
from django_smartbase_admin.engine.dashboard import SBAdminDashboardHtmlWidget
from django_smartbase_admin.engine.menu_item import SBAdminMenuItem
from django_smartbase_admin.views.dashboard_view import SBAdminDashboardView


def _month_weeks(year, month, bookings_by_day, today):
    weeks = []
    for week in calendar_module.Calendar(firstweekday=6).monthdatescalendar(year, month):
        days = []
        for day in week:
            days.append(
                {
                    "date": day,
                    "in_month": day.month == month,
                    "is_today": day == today,
                    "bookings": bookings_by_day.get(day, []),
                }
            )
        weeks.append(days)
    return weeks


class BookingCalendarWidget(SBAdminDashboardHtmlWidget):
    widget_id = "booking_calendar"
    name = "Bookings calendar"
    content_template_name = "sbadmin/booking_calendar.html"

    def get_html_context_data(self, request):
        from hotelbooking.models import Booking

        today = timezone.localdate()
        # ?cal=YYYY-MM picks the first shown month; default is this month.
        first = date(today.year, today.month, 1)
        raw = request.GET.get("cal", "")
        try:
            year, month = (int(part) for part in raw.split("-"))
            first = date(year, month, 1)
        except (ValueError, TypeError):
            pass

        months = []
        cursor = first
        for _ in range(2):
            months.append(cursor)
            cursor = (cursor + timedelta(days=32)).replace(day=1)
        range_start, range_end = months[0], cursor

        bookings = (
            Booking.objects.select_related("room")
            .filter(start_date__lt=range_end, end_date__gt=range_start)
            .order_by("start_date", "guest_name")
        )
        bookings_by_day = {}
        for booking in bookings:
            day = max(booking.start_date, range_start)
            last = min(booking.end_date, range_end)
            while day < last:
                bookings_by_day.setdefault(day, []).append(
                    {
                        "guest": booking.guest_name,
                        "room": booking.room.room_name,
                        "reference": booking.reference or "",
                        "status": booking.status,
                        "payment_status": booking.payment_status,
                        "check_in": day == booking.start_date,
                        "check_out": day == booking.end_date - timedelta(days=1),
                    }
                )
                day += timedelta(days=1)

        prev_month = (first - timedelta(days=1)).replace(day=1)
        next_month = months[1]
        return {
            "months": [
                {
                    "label": month.strftime("%B %Y"),
                    "weeks": _month_weeks(
                        month.year, month.month, bookings_by_day, today
                    ),
                }
                for month in months
            ],
            "prev_cal": prev_month.strftime("%Y-%m"),
            "next_cal": next_month.strftime("%Y-%m"),
            "total_bookings": bookings.count(),
            "confirmed": bookings.filter(status=Booking.STATUS_CONFIRMED).count(),
            "check_ins_today": Booking.objects.filter(
                start_date=today, status=Booking.STATUS_CONFIRMED
            ).count(),
            "check_outs_today": Booking.objects.filter(
                end_date=today, status=Booking.STATUS_CONFIRMED
            ).count(),
        }


config = SBAdminRoleConfiguration(
    default_view=SBAdminMenuItem(view_id="dashboard"),
    menu_items=[
        SBAdminMenuItem(view_id="dashboard", icon="All-application", label="Dashboard"),
        SBAdminMenuItem(view_id="hotelbooking_booking", label="Bookings"),
        SBAdminMenuItem(view_id="hotelbooking_package_booking", label="Package bookings"),
        SBAdminMenuItem(view_id="hotelbooking_tablebooking", label="Table bookings"),
        SBAdminMenuItem(view_id="hotelbooking_room", label="Rooms"),
        SBAdminMenuItem(view_id="hotelbooking_package", label="Packages"),
        SBAdminMenuItem(view_id="hotelbooking_promocode", label="Promo codes"),
        SBAdminMenuItem(view_id="hotelbooking_review", label="Reviews"),
        SBAdminMenuItem(view_id="hotelbooking_lead", label="Leads"),
        SBAdminMenuItem(view_id="hotelbooking_blogpost", label="Blog posts"),
        SBAdminMenuItem(view_id="hotelbooking_event", label="Events"),
        SBAdminMenuItem(view_id="hotelbooking_sitesettings", label="Site settings"),
    ],
    registered_views=[
        SBAdminDashboardView(
            widgets=[BookingCalendarWidget()], title="Hotel dashboard"
        ),
    ],
)


class SBAdminConfiguration(SBAdminConfigurationBase):
    def get_configuration_for_roles(self, user_roles):
        return config
