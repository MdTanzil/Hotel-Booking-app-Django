"""Staff-only quick actions + CSV export for the SmartBase admin."""
import csv

from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET

from .models import Booking

ACTIONS = {
    "confirm": ("Confirm booking", {"status": Booking.STATUS_CONFIRMED}),
    "cancel": ("Cancel booking", {"status": Booking.STATUS_CANCELLED}),
    "mark-paid": ("Mark as paid", {"payment_status": Booking.PAYMENT_PAID}),
    "mark-unpaid": ("Mark as unpaid", {"payment_status": Booking.PAYMENT_UNPAID}),
}


@staff_member_required
def booking_quick_action(request, booking_id, action):
    if action not in ACTIONS:
        return HttpResponseNotAllowed(["GET", "POST"])
    booking = get_object_or_404(Booking.objects.select_related("room"), pk=booking_id)
    label, updates = ACTIONS[action]
    if request.method == "POST":
        for field, value in updates.items():
            setattr(booking, field, value)
        booking.save(update_fields=list(updates))
        return redirect("/admin/hotelbooking/booking/")
    return render(
        request,
        "sbadmin/quick_action_confirm.html",
        {"booking": booking, "label": label},
    )


@staff_member_required
@require_GET
def bookings_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="bookings.csv"'
    writer = csv.writer(response)
    writer.writerow(
        ["Reference", "Guest", "Email", "Phone", "Room", "Check-in",
         "Check-out", "Nights", "Total", "Status", "Payment", "Method"]
    )
    bookings = Booking.objects.select_related("room").order_by("-start_date")
    for b in bookings:
        writer.writerow(
            [b.reference or "", b.guest_name, b.contact_email, b.phone_number,
             b.room.room_name, b.start_date, b.end_date, b.nights,
             b.stay_total, b.status, b.payment_status, b.payment_method]
        )
    return response
