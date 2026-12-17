"""config URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.contrib import admin
from django.conf.urls.static import static
from django.conf import settings
from django.urls import path, include
from hotelbooking import urls as hotelbooking_url
from hotelbooking import sbadmin as _sbadmin  # noqa: F401  (registers SmartBase admins)
from django_smartbase_admin.admin.site import sb_admin_site

from hotelbooking.admin_actions import booking_quick_action, bookings_csv
from hotelbooking.staff_board import staff_board

urlpatterns = [
    path("admin/booking-actions/<int:booking_id>/<slug:action>/", booking_quick_action),
    path("admin/bookings-export.csv", bookings_csv),
    path("admin/staff-board/", staff_board, name="staff-board"),
    path("admin/", sb_admin_site.urls),
    path("i18n/", include("django.conf.urls.i18n")),
    path("", include(hotelbooking_url)),
    path('ckeditor/', include('ckeditor_uploader.urls')),
    path("accounts/", include("allauth.urls")),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    urlpatterns += staticfiles_urlpatterns()
