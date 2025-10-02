"""
URL configuration for webEnglishCenter project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
"""

from allauth.account import views as account_views
from django.contrib import admin
from django.urls import include, path

account_patterns = [
    path(
        "login/",
        account_views.LoginView.as_view(template_name="public/login.html"),
        name="account_login",
    ),
    path(
        "signup/",
        account_views.SignupView.as_view(template_name="public/signup.html"),
        name="account_signup",
    ),
    path(
        "password/reset/",
        account_views.PasswordResetView.as_view(
            template_name="public/reset_password.html"
        ),
        name="account_reset_password",
    ),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include(account_patterns)),
    path("accounts/", include("allauth.urls")),
]
