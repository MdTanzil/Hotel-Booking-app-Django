"""Inventory-aware availability.

A Room is a category (e.g. Deluxe King) with physical RoomUnits
(501, 502, ...). Guests book the category; a booking holds inventory
while pending or confirmed, and staff assign the actual unit number
when they confirm. Categories with no units defined yet fall back to
the old single-room behaviour so nothing breaks before setup.
"""
from datetime import timedelta

from .models import Booking

HOLDING_STATUSES = [Booking.STATUS_PENDING, Booking.STATUS_CONFIRMED]


def unit_count(room):
    count = room.units.filter(active=True).count()
    return count if count else 1


def overlapping_bookings(room, start, end, exclude_pk=None):
    qs = Booking.objects.filter(
        room=room, status__in=HOLDING_STATUSES,
        start_date__lt=end, end_date__gt=start,
    )
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return qs


def inventory_available(room, start, end, exclude_pk=None):
    """True if at least one unit is free on every night of the stay."""
    capacity = unit_count(room)
    bookings = list(overlapping_bookings(room, start, end, exclude_pk))
    day = start
    while day < end:
        taken = sum(1 for b in bookings if b.start_date <= day < b.end_date)
        if taken >= capacity:
            return False
        day += timedelta(days=1)
    return True


def free_units(room, start, end, exclude_pk=None):
    """Units staff can assign for these dates (no overlapping booking)."""
    busy = overlapping_bookings(room, start, end, exclude_pk).exclude(
        unit__isnull=True
    ).values_list("unit_id", flat=True)
    return room.units.filter(active=True).exclude(pk__in=busy).order_by(
        "floor", "number"
    )
