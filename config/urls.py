from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("school.urls")),
    path("gayb/", include("gaybai.urls")),
    # Pòtay koneksyon pou TOUT wòl (secretaire, directeur, professeur, parent...)
    path("kont/konekte/", auth_views.LoginView.as_view(template_name="login.html"), name="login"),
    path("kont/dekonekte/", auth_views.LogoutView.as_view(), name="logout"),
]
