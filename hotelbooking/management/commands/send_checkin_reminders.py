"""Send a check-in reminder to guests arriving tomorrow.

    Only confirmed room bookings whose check-in is tomorrow and who
    have not had a reminder yet are mailed, so the command can run
    every day (e.g. from cron) without ever mailing anyone twice.

        python manage.py send_checkin_reminders
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from hotelbooking.emails import send_checkin_reminder
from hotelbooking.models import Booking


class Command(BaseCommand):
    help = "Email a check-in reminder to guests arriving tomorrow."

    def handle(self, *args, **options):
        tomorrow = timezone.now().date() + timedelta(days=1)
        due = Booking.objects.filter(
            status=Booking.STATUS_CONFIRMED,
            start_date=tomorrow,
            reminder_sent_at__isnull=True,
        )
        sent = 0
        for booking in due:
            if send_checkin_reminder(booking):
                booking.reminder_sent_at = timezone.now()
                booking.save(update_fields=["reminder_sent_at"])
                sent += 1
        self.stdout.write(
            self.style.SUCCESS(
                f"Check-in reminders sent: {sent} of {due.count()} due."
            )
        )
