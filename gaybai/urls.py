from django.urls import path

from . import views

urlpatterns = [
    path("dashboard/", views.dashboard_data, name="gayb_dashboard"),
    path("chat/", views.chat, name="gayb_chat"),
    path("speak/", views.speak, name="gayb_speak"),
    path("history/", views.history, name="gayb_history"),
    path("audit/", views.audit, name="gayb_audit"),
]
