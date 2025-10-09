from allauth.account import views as account_views
from django.contrib import admin
from django.http import HttpResponseRedirect
from django.urls import include, path
from main.views import LoginHTMXView, LogoutView


def _no_signup(request, *args, **kwargs):
    return HttpResponseRedirect("/accounts/login/")


urlpatterns = [
    path("admin/", admin.site.urls),
    # Override allauth (đặt TRƯỚC allauth.urls)
    path("accounts/login/", LoginHTMXView.as_view(), name="account_login"),
    path("accounts/logout/", LogoutView.as_view(), name="account_logout"),
    path("accounts/signup/", _no_signup, name="account_signup"),
    path(
        "accounts/password/reset/",
        account_views.PasswordResetView.as_view(
            template_name="account/reset_password.html"
        ),
        name="account_reset_password",
    ),
    path(
        "accounts/password/change/",
        account_views.PasswordChangeView.as_view(),
        name="account_change_password",
    ),
    # 👉 Chỉ một dòng này để kéo toàn bộ 5 khu
    path("", include("main.urls")),
    # Phần còn lại của allauth
    path("accounts/", include(("allauth.urls", "allauth"), namespace="allauth")),
]
