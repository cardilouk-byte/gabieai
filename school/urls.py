from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("jesyon/", views.gestion, name="gestion"),
    path("api/classes/", views.api_classes, name="api_classes"),
    path("api/subjects/", views.api_subjects, name="api_subjects"),
    path("api/students/", views.api_students, name="api_students"),
    path("api/fees/", views.api_fees, name="api_fees"),
    path("api/grades/save/", views.api_save_grade, name="api_save_grade"),
    path("api/attendance/save/", views.api_save_attendance, name="api_save_attendance"),
    path("api/fees/create/", views.api_create_fee, name="api_create_fee"),
    path("api/fees/pay/", views.api_record_payment, name="api_record_payment"),
]
