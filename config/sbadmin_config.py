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



class StatsWidget(SBAdminDashboardHtmlWidget):
    widget_id = "hotel_stats"
    name = "Hotel stats"
    content_template_name = "sbadmin/stats.html"

    def get_html_context_data(self, request):
        from hotelbooking.models import Booking, Lead, Room

        today = timezone.localdate()
        month_start = today.replace(day=1)
        confirmed = Booking.objects.filter(status=Booking.STATUS_CONFIRMED)
        month_bookings = confirmed.filter(start_date__gte=month_start)
        revenue_paid = sum(
            (b.stay_total for b in month_bookings.filter(
                payment_status=Booking.PAYMENT_PAID).select_related("room")), 0)
        revenue_unpaid = sum(
            (b.stay_total for b in month_bookings.filter(
                payment_status=Booking.PAYMENT_UNPAID).select_related("room")), 0)
        rooms_total = Room.objects.count()
        occupied_today = confirmed.filter(
            start_date__lte=today, end_date__gt=today).values("room").distinct().count()
        occupancy = round(occupied_today * 100 / rooms_total) if rooms_total else 0

        chart = []
        cursor = month_start
        for _ in range(6):
            nxt = (cursor + timedelta(days=32)).replace(day=1)
            rows = confirmed.filter(
                start_date__gte=cursor, start_date__lt=nxt).select_related("room")
            chart.append({
                "label": cursor.strftime("%b"),
                "bookings": rows.count(),
                "revenue": float(sum((b.stay_total for b in rows), 0)),
            })
            cursor = (cursor - timedelta(days=1)).replace(day=1)
        chart.reverse()
        peak = max((c["revenue"] for c in chart), default=0) or 1
        for c in chart:
            c["height"] = max(4, round(c["revenue"] * 100 / peak))

        return {
            "check_ins_today": confirmed.filter(start_date=today).count(),
            "check_outs_today": confirmed.filter(end_date=today).count(),
            "month_bookings": month_bookings.count(),
            "revenue_paid": revenue_paid,
            "revenue_unpaid": revenue_unpaid,
            "occupancy": occupancy,
            "occupied_today": occupied_today,
            "rooms_total": rooms_total,
            "unpaid_bookings": confirmed.filter(
                payment_status=Booking.PAYMENT_UNPAID).count(),
            "new_leads": Lead.objects.filter(status=Lead.STATUS_NEW).count(),
            "chart": chart,
        }


class AvailabilityWidget(SBAdminDashboardHtmlWidget):
    widget_id = "room_availability"
    name = "Room availability"
    content_template_name = "sbadmin/availability.html"

    def get_html_context_data(self, request):
        from hotelbooking.models import Booking, Room

        today = timezone.localdate()
        days = [today + timedelta(days=i) for i in range(14)]
        bookings = Booking.objects.filter(
            status=Booking.STATUS_CONFIRMED,
            start_date__lt=days[-1] + timedelta(days=1),
            end_date__gt=today,
        ).select_related("room")
        by_room_day = {}
        for b in bookings:
            day = max(b.start_date, today)
            while day < min(b.end_date, days[-1] + timedelta(days=1)):
                by_room_day[(b.room_id, day)] = b
                day += timedelta(days=1)
        rows = []
        for room in Room.objects.order_by("room_name"):
            cells = []
            for day in days:
                b = by_room_day.get((room.pk, day))
                cells.append({
                    "booked": bool(b),
                    "guest": b.guest_name if b else "",
                    "paid": bool(b) and b.payment_status == Booking.PAYMENT_PAID,
                })
            rows.append({"room": room.room_name, "cells": cells})
        return {"days": days, "rows": rows}


def _menu_items():
    from hotelbooking.models import Booking, Lead
    try:
        unpaid = Booking.objects.filter(status=Booking.STATUS_PENDING).count()
        new_leads = Lead.objects.filter(status=Lead.STATUS_NEW).count()
    except Exception:
        unpaid = new_leads = 0
    bookings_label = f"Bookings ({unpaid} pending)" if unpaid else "Bookings"
    leads_label = f"Leads ({new_leads} new)" if new_leads else "Leads"
    return [
        SBAdminMenuItem(view_id="dashboard", icon="All-application", label="Dashboard"),
        SBAdminMenuItem(view_id="hotelbooking_booking", label=bookings_label),
        SBAdminMenuItem(view_id="hotelbooking_package_booking", label="Package bookings"),
        SBAdminMenuItem(view_id="hotelbooking_tablebooking", label="Table bookings"),
        SBAdminMenuItem(view_id="hotelbooking_room", label="Rooms"),
        SBAdminMenuItem(view_id="hotelbooking_roomunit", label="Room numbers"),
        SBAdminMenuItem(view_id="hotelbooking_package", label="Packages"),
        SBAdminMenuItem(view_id="hotelbooking_promocode", label="Promo codes"),
        SBAdminMenuItem(view_id="hotelbooking_review", label="Reviews"),
        SBAdminMenuItem(view_id="hotelbooking_lead", label=leads_label),
        SBAdminMenuItem(view_id="hotelbooking_blogpost", label="Blog posts"),
        SBAdminMenuItem(view_id="hotelbooking_event", label="Events"),
        SBAdminMenuItem(view_id="hotelbooking_sitesettings", label="Site settings"),
    ]


config = SBAdminRoleConfiguration(
    default_view=SBAdminMenuItem(view_id="dashboard"),
    menu_items=_menu_items(),
    registered_views=[
        SBAdminDashboardView(
            widgets=[StatsWidget(), BookingCalendarWidget(), AvailabilityWidget()], title="Hotel dashboard"
        ),
    ],
)


class SBAdminConfiguration(SBAdminConfigurationBase):
    def get_configuration_for_roles(self, user_roles):
        # Refresh the unpaid/new counts in the existing menu labels.
        fresh = {item.view_id: item.label for item in _menu_items()}
        for item in config.menu_items:
            if item.view_id in fresh:
                item.label = fresh[item.view_id]
        return config
