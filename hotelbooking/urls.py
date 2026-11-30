from django.urls import path
from .views import (
    HomeTemplate,
    RoomsTemplate,
    PackageTemplate,
    RoomDetails,
    CreateBookingRoom,
    PackageBookingCreateView,
    MyBookingsView,
    CancelRoomBookingView,
    CancelPackageBookingView,
    ChangeBookingDatesView,
    PayNowView,
    PaymentSuccessView,
    PaymentCancelView,
    StripeWebhookView,
    AddReviewView,
    DeleteReviewView,
    PoliciesFaqView,
    FindBookingView,
    GuestBookingDetailView,
    GuestCancelBookingView,
    GuestPayView,
    BlogDetailView,
    EventListView,
    EventDetailView,
    GalleryView,
    BookingInvoiceView,
    WhatsIncludedView,
    RestaurantsTemplateView,
    AboutUsTemplateView,
    BlogTemplateView,
    ContactFormView
    
    
)

app_name = "hotelbooking"
urlpatterns = [
    path("", HomeTemplate.as_view(), name="home"),
    path("rooms/", RoomsTemplate.as_view(), name="rooms"),
    path("package/", PackageTemplate.as_view(), name="packages"),
    path("details-room/<str:pk>", RoomDetails.as_view(), name="details-room"),
    path(
        "details-room/<str:pk>/review/",
        AddReviewView.as_view(),
        name="add-review",
    ),
    path(
        "reviews/<int:pk>/delete/",
        DeleteReviewView.as_view(),
        name="delete-review",
    ),
    path("booking-room/<str:pk>", CreateBookingRoom.as_view(), name="booking-room"),
    path(
        "booking-package/<str:pk>",
        PackageBookingCreateView.as_view(),
        name="booking-package",
    ),
    path("my-bookings/", MyBookingsView.as_view(), name="my-bookings"),
    path(
        "my-bookings/<str:reference>/invoice/",
        BookingInvoiceView.as_view(),
        name="booking-invoice",
    ),
    path(
        "my-bookings/cancel-room/<str:reference>/",
        CancelRoomBookingView.as_view(),
        name="cancel-room-booking",
    ),
    path(
        "my-bookings/cancel-package/<str:reference>/",
        CancelPackageBookingView.as_view(),
        name="cancel-package-booking",
    ),
    path(
        "my-bookings/change-dates/<str:reference>/",
        ChangeBookingDatesView.as_view(),
        name="change-booking-dates",
    ),
    path(
        "my-bookings/pay/<str:kind>/<str:reference>/",
        PayNowView.as_view(),
        name="pay-now",
    ),
    path(
        "my-bookings/payment/success/",
        PaymentSuccessView.as_view(),
        name="payment-success",
    ),
    path(
        "my-bookings/payment/cancelled/",
        PaymentCancelView.as_view(),
        name="payment-cancel",
    ),
    path("stripe-webhook/", StripeWebhookView.as_view(), name="stripe-webhook"),
    path('restaurants/', RestaurantsTemplateView.as_view(),name='restaurants_home'),
    path('about-us/', AboutUsTemplateView.as_view(),name='about-us'),
    path('blog/', BlogTemplateView.as_view(),name='blog'),
    path('blog/<slug:slug>/', BlogDetailView.as_view(), name='blog-detail'),
    path('events/', EventListView.as_view(), name='events'),
    path('gallery/', GalleryView.as_view(), name='gallery'),
    path('events/<slug:slug>/', EventDetailView.as_view(), name='event-detail'),
    path('whats-included/', WhatsIncludedView.as_view(), name='whats-included'),
    path('policies/', PoliciesFaqView.as_view(), name='policies-faq'),
    path("find-booking/", FindBookingView.as_view(), name="find-booking"),
    path(
        "find-booking/<str:reference>/",
        GuestBookingDetailView.as_view(),
        name="guest-booking-detail",
    ),
    path(
        "find-booking/<str:reference>/cancel/",
        GuestCancelBookingView.as_view(),
        name="guest-cancel-booking",
    ),
    path(
        "find-booking/<str:reference>/pay/",
        GuestPayView.as_view(),
        name="guest-pay-booking",
    ),
    path('contact/', ContactFormView.as_view(),name='contact-us'),
    
    
    
    
]
