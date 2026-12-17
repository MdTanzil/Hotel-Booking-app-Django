from django.forms import ModelForm
from django import forms
from .models import Booking, Package_Booking, Contact, Review, Lead, TableBooking, PromoCode
from datetime import datetime

# Create the form class.


class BookingForm(ModelForm):
    guest_name = forms.CharField(required=True, label="Name")
    email = forms.EmailField(
        required=True,
        label="Email",
        help_text="Your confirmation and booking reference will be sent here.",
    )
    start_date = forms.DateField(
        required=True,
        label="Check in Date",
        widget=forms.DateInput(attrs={"type": "date", "min": datetime.now().date()}),
    )
    end_date = forms.DateField(
        required=True,
        label="Check out Date",
        widget=forms.DateInput(attrs={"type": "date", "min": datetime.now().date()}),
    )
    payment_method = forms.ChoiceField(
        label="How would you like to pay?",
        choices=Booking.PAYMENT_METHOD_CHOICES,
        widget=forms.RadioSelect,
        initial=Booking.PAY_AT_PROPERTY,
    )
    promo_code = forms.CharField(
        required=False,
        label="Promo code",
        help_text=(
            "Have a code? Enter it here — the discount is applied when "
            "you book. If the code beats the member rate, the code's "
            "discount is used instead."
        ),
    )
    special_requests = forms.CharField(
        required=False,
        label="Special requests",
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text=(
            "Anything we should know? For example early check-in, "
            "an extra bed or airport pickup."
        ),
    )

    nid_passport = forms.CharField(
        required=False,
        label="NID / Passport number",
        help_text="Needed at check-in. You can also show it at reception.",
    )

    def __init__(self, *args, stripe_available=True, **kwargs):
        super().__init__(*args, **kwargs)
        if not stripe_available:
            self.fields["payment_method"].choices = [
                c for c in Booking.PAYMENT_METHOD_CHOICES
                if c[0] != Booking.PAY_ONLINE
            ]

    class Meta:
        model = Booking
        exclude = ["active", "room", "unit", "user", "reference", "status",
                   "payment_status", "discount_rate", "promo_code",
                   "checked_in_at", "checked_out_at", "reminder_sent_at"]

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")
        if start_date and end_date and end_date <= start_date:
            self.add_error("end_date", "Check out date must be after check in date.")
        code = (cleaned_data.get("promo_code") or "").strip()
        if code:
            promo = PromoCode.objects.filter(code__iexact=code).first()
            if not promo:
                self.add_error("promo_code", "This promo code doesn't exist.")
            elif not promo.is_valid():
                self.add_error(
                    "promo_code",
                    "This promo code has expired or is no longer valid.",
                )
            else:
                cleaned_data["promo_code"] = promo
        else:
            cleaned_data["promo_code"] = None
        return cleaned_data


class PackageBookingForm(ModelForm):
    email = forms.EmailField(
        required=True,
        label="Email",
        help_text="Your confirmation and booking reference will be sent here.",
    )
    special_requests = forms.CharField(
        required=False,
        label="Special requests",
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text=(
            "Anything we should know? For example early check-in, "
            "an extra bed or airport pickup."
        ),
    )
    payment_method = forms.ChoiceField(
        label="How would you like to pay?",
        choices=Package_Booking.PAYMENT_METHOD_CHOICES,
        widget=forms.RadioSelect,
        initial=Package_Booking.PAY_AT_PROPERTY,
    )

    def __init__(self, *args, stripe_available=True, **kwargs):
        super().__init__(*args, **kwargs)
        if not stripe_available:
            self.fields["payment_method"].choices = [
                (Package_Booking.PAY_AT_PROPERTY, "Pay at the hotel")
            ]

    class Meta:
        model = Package_Booking
        exclude = ["package", "active", "user", "reference", "status", "payment_status"]


class FindBookingForm(forms.Form):
    reference = forms.CharField(
        label="Booking reference",
        max_length=12,
        help_text="For example HB-XXXXXX — it was in your confirmation message.",
    )
    email = forms.EmailField(label="Email used for the booking")


class ChangeDatesForm(ModelForm):
    start_date = forms.DateField(
        required=True,
        label="New check in Date",
        widget=forms.DateInput(attrs={"type": "date", "min": datetime.now().date()}),
    )
    end_date = forms.DateField(
        required=True,
        label="New check out Date",
        widget=forms.DateInput(attrs={"type": "date", "min": datetime.now().date()}),
    )

    class Meta:
        model = Booking
        fields = ["start_date", "end_date"]

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")
        if start_date and end_date and end_date <= start_date:
            self.add_error("end_date", "Check out date must be after check in date.")
        return cleaned_data

class ContactForm(ModelForm):
    
    class Meta:
        model = Contact
        fields = ['name', 'email', 'phone_number', 'subject', 'message']


class ReviewForm(ModelForm):
    rating = forms.TypedChoiceField(
        choices=[
            (5, "5 - Excellent"),
            (4, "4 - Very good"),
            (3, "3 - Good"),
            (2, "2 - Fair"),
            (1, "1 - Poor"),
        ],
        coerce=int,
        widget=forms.RadioSelect,
    )
    text = forms.CharField(
        label="Your review",
        widget=forms.Textarea(attrs={"rows": 3, "maxlength": "1000"}),
    )

    class Meta:
        model = Review
        fields = ["rating", "text"]



class LeadForm(ModelForm):
    start_date = forms.DateField(
        required=True,
        label="Arrival date",
        widget=forms.DateInput(attrs={"type": "date", "min": datetime.now().date()}),
    )
    end_date = forms.DateField(
        required=True,
        label="Departure date",
        widget=forms.DateInput(attrs={"type": "date", "min": datetime.now().date()}),
    )
    message = forms.CharField(
        label="Tell us about your event",
        required=False,
        widget=forms.Textarea(attrs={"rows": 4}),
        help_text="Anything that helps us prepare a quote: occasion, schedule, dining or meeting needs.",
    )

    class Meta:
        model = Lead
        fields = [
            "name",
            "email",
            "phone_number",
            "event_type",
            "start_date",
            "end_date",
            "adult_member",
            "child",
            "rooms_needed",
            "message",
        ]
        labels = {
            "adult_member": "Adults",
            "child": "Children",
            "rooms_needed": "Rooms needed",
        }

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")
        if start_date and end_date and end_date <= start_date:
            self.add_error("end_date", "Departure date must be after arrival date.")
        return cleaned_data


class TableBookingForm(ModelForm):
    date = forms.DateField(
        required=True,
        label="Date",
        widget=forms.DateInput(attrs={"type": "date", "min": datetime.now().date()}),
    )
    occasion = forms.CharField(
        label="Occasion (optional)",
        required=False,
        help_text="Birthday, anniversary, business dinner — anything we should know.",
    )
    message = forms.CharField(
        label="Anything else? (optional)",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    class Meta:
        model = TableBooking
        fields = [
            "name",
            "email",
            "phone_number",
            "date",
            "time",
            "guests",
            "occasion",
            "message",
        ]

    def clean_guests(self):
        guests = self.cleaned_data.get("guests")
        if guests is not None and not 1 <= guests <= 12:
            raise forms.ValidationError(
                "Tables seat 1 to 12 guests — for larger parties, please use the group enquiry form on the Contact page."
            )
        return guests
