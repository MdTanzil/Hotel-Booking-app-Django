"""Admin dashboard figures: occupancy, arrivals/departures, revenue.

Occupancy rate = booked room-nights / available room-nights, for the
viewed month. A room-night is one room booked for one night; a booking
from the 10th to the 13th is 3 room-nights. Cancelled bookings never
count. Revenue is the locked-in stay total of confirmed room bookings
starting in the month, plus confirmed package bookings made in the
month.
"""

import calendar as calendar_module
from datetime import date, timedelta
from decimal import Decimal

from .models import Booking, Lead, Package_Booking, Room, TableBooking


def month_bounds(year, month):
    first_day = date(year, month, 1)
    last_day = date(year, month, calendar_module.monthrange(year, month)[1])
    return first_day, last_day


def overlap_nights(start, end, first_day, last_day):
    """Nights of the stay [start, end) that fall inside the month.

    A booking's end_date is the check-out day, so the last night is
    end_date - 1 day. A stay entirely outside the month is 0 nights.
    """
    window_start = max(start, first_day)
    window_end = min(end, last_day + timedelta(days=1))
    return max(0, (window_end - window_start).days)


def occupancy(year, month):
    """Occupancy for one month, overall and per room."""
    first_day, last_day = month_bounds(year, month)
    days_in_month = (last_day - first_day).days + 1
    rooms = list(Room.objects.filter(active=True).order_by("room_name"))
    available_nights = len(rooms) * days_in_month

    bookings = Booking.objects.filter(
        status=Booking.STATUS_CONFIRMED,
        start_date__lte=last_day,
        end_date__gt=first_day,
    ).select_related("room")
    by_room = {}
    for booking in bookings:
        nights = overlap_nights(
            booking.start_date, booking.end_date, first_day, last_day
        )
        by_room[booking.room_id] = by_room.get(booking.room_id, 0) + nights

    per_room = []
    booked_nights = 0
    for room in rooms:
        nights = by_room.get(room.id, 0)
        booked_nights += nights
        per_room.append(
            {
                "room": room,
                "nights": nights,
                "rate": round(nights / days_in_month * 100, 1)
                if days_in_month
                else 0.0,
            }
        )

    rate = (
        round(booked_nights / available_nights * 100, 1)
        if available_nights
        else 0.0
    )
    return {
        "rate": rate,
        "booked_nights": booked_nights,
        "available_nights": available_nights,
        "days_in_month": days_in_month,
        "per_room": per_room,
    }


def month_summary(year, month, today=None):
    """Everything the dashboard page shows for one month."""
    today = today or date.today()
    first_day, last_day = month_bounds(year, month)
    confirmed = Booking.objects.filter(status=Booking.STATUS_CONFIRMED)

    room_starts = confirmed.filter(
        start_date__gte=first_day, start_date__lte=last_day
    ).select_related("room")
    room_revenue = sum(
        (b.stay_total_amount() for b in room_starts), Decimal("0")
    )
    package_starts = Package_Booking.objects.filter(
        status=Package_Booking.STATUS_CONFIRMED,
        created_at__date__gte=first_day,
        created_at__date__lte=last_day,
    ).select_related("package")
    package_revenue = sum(
        (Decimal(pb.package.price) for pb in package_starts), Decimal("0")
    )

    return {
        "year": year,
        "month": month,
        "month_name": calendar_module.month_name[month],
        "today": today,
        "occupancy": occupancy(year, month),
        "arrivals_today": list(
            confirmed.filter(start_date=today)
            .select_related("room")
            .order_by("guest_name")
        ),
        "departures_today": list(
            confirmed.filter(end_date=today)
            .select_related("room")
            .order_by("guest_name")
        ),
        "upcoming_arrivals": list(
            confirmed.filter(
                start_date__gt=today,
                start_date__lte=today + timedelta(days=7),
            )
            .select_related("room")
            .order_by("start_date", "guest_name")
        ),
        "bookings_starting": room_starts.count(),
        "package_bookings": package_starts.count(),
        "cancellations": Booking.objects.filter(
            status=Booking.STATUS_CANCELLED,
            start_date__gte=first_day,
            start_date__lte=last_day,
        ).count(),
        "room_revenue": room_revenue,
        "package_revenue": package_revenue,
        "revenue": room_revenue + package_revenue,
        "new_leads": Lead.objects.filter(status=Lead.STATUS_NEW).count(),
        "table_bookings_today": TableBooking.objects.filter(
            date=today,
        )
        .exclude(status=TableBooking.STATUS_CANCELLED)
        .count(),
    }
