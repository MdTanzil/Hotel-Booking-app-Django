"""Realtime staff board: room numbers, pending confirmations, walk-ins.

Staff-only. The page auto-refreshes every 10 seconds so reception and
housekeeping always see the same state. Guests never see room numbers;
staff assign a unit here when confirming a pending booking.
"""
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .availability import free_units, inventory_available
from .models import Booking, Room, RoomUnit


def _board_context():
    today = timezone.localdate()
    units = RoomUnit.objects.select_related("room").filter(active=True)
    current = {}
    for b in Booking.objects.filter(
        status=Booking.STATUS_CONFIRMED, unit__isnull=False,
        start_date__lte=today, end_date__gt=today,
    ).select_related("unit"):
        current[b.unit_id] = b
    floors = {}
    for unit in units:
        floors.setdefault(unit.floor, []).append(
            {"unit": unit, "booking": current.get(unit.pk)}
        )
    pending = []
    for b in Booking.objects.filter(status=Booking.STATUS_PENDING).select_related(
        "room"
    ).order_by("start_date", "created_at"):
        pending.append(
            {"booking": b, "free_units": free_units(b.room, b.start_date, b.end_date, exclude_pk=b.pk)}
        )
    arrivals = Booking.objects.filter(
        status=Booking.STATUS_CONFIRMED, start_date=today, checked_in_at__isnull=True
    ).select_related("room", "unit")
    departures = Booking.objects.filter(
        status=Booking.STATUS_CONFIRMED, end_date=today, checked_out_at__isnull=True
    ).select_related("room", "unit")
    return {
        "floors": sorted(floors.items()),
        "pending": pending,
        "arrivals": arrivals,
        "departures": departures,
        "rooms": Room.objects.filter(active=True),
        "today": today,
        "tomorrow": today + timedelta(days=1),
        "unit_statuses": RoomUnit.STATUS_CHOICES,
    }


@staff_member_required
def staff_board(request):
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "confirm":
            booking = get_object_or_404(Booking, pk=request.POST.get("booking_id"))
            unit = get_object_or_404(RoomUnit, pk=request.POST.get("unit_id"))
            if unit.room_id != booking.room_id:
                messages.error(request, "That room number is a different category.")
            elif unit not in free_units(
                booking.room, booking.start_date, booking.end_date,
                exclude_pk=booking.pk,
            ):
                messages.error(
                    request,
                    f"Room {unit.number} is already booked for those dates.",
                )
            else:
                booking.unit = unit
                booking.status = Booking.STATUS_CONFIRMED
                booking.save(update_fields=["unit", "status"])
                messages.success(
                    request,
                    f"{booking.reference} confirmed — room {unit.number} "
                    f"assigned to {booking.guest_name}.",
                )
        elif action == "reject":
            booking = get_object_or_404(Booking, pk=request.POST.get("booking_id"))
            booking.status = Booking.STATUS_CANCELLED
            booking.save(update_fields=["status"])
            messages.success(request, f"{booking.reference} cancelled.")
        elif action == "check_in":
            booking = get_object_or_404(Booking, pk=request.POST.get("booking_id"))
            booking.checked_in_at = timezone.now()
            booking.save(update_fields=["checked_in_at"])
            if booking.unit:
                booking.unit.status = RoomUnit.STATUS_OCCUPIED
                booking.unit.save(update_fields=["status"])
            messages.success(request, f"{booking.guest_name} checked in.")
        elif action == "check_out":
            booking = get_object_or_404(Booking, pk=request.POST.get("booking_id"))
            booking.checked_out_at = timezone.now()
            booking.save(update_fields=["checked_out_at"])
            if booking.unit:
                booking.unit.status = RoomUnit.STATUS_DIRTY
                booking.unit.save(update_fields=["status"])
            messages.success(
                request, f"{booking.guest_name} checked out — room marked dirty."
            )
        elif action == "unit_status":
            unit = get_object_or_404(RoomUnit, pk=request.POST.get("unit_id"))
            status = request.POST.get("status")
            if status in dict(RoomUnit.STATUS_CHOICES):
                unit.status = status
                unit.save(update_fields=["status"])
                messages.success(request, f"Room {unit.number} → {unit.get_status_display()}.")
        elif action == "walk_in":
            room = get_object_or_404(Room, pk=request.POST.get("room_id"))
            unit = get_object_or_404(RoomUnit, pk=request.POST.get("unit_id"))
            try:
                start = date.fromisoformat(request.POST.get("start_date", ""))
                end = date.fromisoformat(request.POST.get("end_date", ""))
            except ValueError:
                messages.error(request, "Walk-in: choose valid dates.")
                return redirect("staff-board")
            if end <= start or not inventory_available(room, start, end):
                messages.error(request, "Walk-in: no room free for those dates.")
            elif unit not in free_units(room, start, end):
                messages.error(request, f"Room {unit.number} is booked then.")
            else:
                booking = Booking.objects.create(
                    room=room, unit=unit,
                    guest_name=request.POST.get("guest_name", "").strip() or "Walk-in guest",
                    phone_number=request.POST.get("phone_number", "").strip(),
                    email=request.POST.get("email", "").strip(),
                    nid_passport=request.POST.get("nid_passport", "").strip(),
                    start_date=start, end_date=end,
                    status=Booking.STATUS_CONFIRMED,
                    payment_method=request.POST.get("payment_method", Booking.PAY_CASH),
                    payment_status=(
                        Booking.PAYMENT_PAID
                        if request.POST.get("paid")
                        else Booking.PAYMENT_UNPAID
                    ),
                    checked_in_at=timezone.now() if start == timezone.localdate() else None,
                )
                if booking.checked_in_at:
                    unit.status = RoomUnit.STATUS_OCCUPIED
                    unit.save(update_fields=["status"])
                messages.success(
                    request,
                    f"Walk-in booked: {booking.reference}, room {unit.number}, "
                    f"total ৳{booking.grand_total}.",
                )
        return redirect("staff-board")
    return render(request, "sbadmin/staff_board.html", _board_context())
