# main/views.py
from __future__ import annotations

import calendar
import json
import logging
from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, cast
from urllib.parse import quote_plus, unquote_plus

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Avg, Count, Max, Sum
from django.db.models.functions import TruncMonth
from django.http import (
    Http404,
    HttpRequest,
    HttpResponse,
    HttpResponseForbidden,
    HttpResponseRedirect,
)
from django.shortcuts import get_object_or_404, redirect, render, resolve_url
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.generic import (
    CreateView,
    DeleteView,
    FormView,
    ListView,
    TemplateView,
    UpdateView,
)
from tablib import Dataset

from .filters import StudentFilter, TeacherFilter
from .forms import (
    ClassForm,
    CourseForm,
    FinancialManagerForm,
    StudentForm,
    StudentImportForm,
    TeacherForm,
)
from .models import (
    Assignment,
    Class,
    Course,
    Exam,
    FinancialManager,
    FinancialRecord,
    FinancialReport,
    Lesson,
    Payment,
    Schedule,
    Student,
    Teacher,
)
from .resources import StudentResource

logger = logging.getLogger(__name__)
UserModel = get_user_model()

ROLE_CONFIG: dict[str, dict[str, str]] = {
    "student": {
        "group": "student",
        "default_password": "12345678",
        "portal_url_name": "student:home",
        "label": _("Học viên"),
    },
    "teacher": {
        "group": "teacher",
        "default_password": "88888888",
        "portal_url_name": "teacher:home",
        "label": _("Giảng viên"),
    },
    "finance": {
        "group": "finance",
        "default_password": "68686868",
        "portal_url_name": "finance:home",
        "label": _("Nhân viên tài chính"),
    },
}

# ============================================================
# Public landing page
# ============================================================

COURSES = [
    {
        "slug": "foundation",
        "title": "IELTS Foundation",
        "description": "Introductory course that builds the English fundamentals.",
        "image": "https://images.unsplash.com/photo-1523050854058-8df90110c9f1?auto=format&fit=crop&w=900&q=80",
    },
    {
        "slug": "intermediate",
        "title": "IELTS Intermediate",
        "description": "Strengthen exam strategies and expand vocabulary.",
        "image": "https://images.unsplash.com/photo-1503676260728-1c00da094a0b?auto=format&fit=crop&w=900&q=80",
    },
    {
        "slug": "advanced",
        "title": "IELTS Advanced",
        "description": "Intensive training with native teachers targeting band 7+.",
        "image": "https://images.unsplash.com/photo-1516321318423-f06f85e504b3?auto=format&fit=crop&w=900&q=80",
    },
]

STATS = [
    {"value": "2000+", "label": "Students"},
    {"value": "98%", "label": "Satisfaction"},
    {"value": "50+", "label": "Teachers"},
    {"value": "7.5+", "label": "Average band"},
]


def _get_course(slug: str):
    for c in COURSES:
        if c["slug"] == slug:
            return c
    return None


def home(request: HttpRequest) -> HttpResponse:
    """Public landing page with HTMX partial rendering."""
    is_htmx = request.headers.get("HX-Request") == "true"

    if request.method == "POST":
        if is_htmx:
            name = (request.POST.get("name") or "guest").strip() or "guest"
            return render(
                request, "public/partials/consultation_success.html", {"name": name}
            )
        return render(
            request,
            "public/home.html",
            {
                "courses": COURSES,
                "stats": STATS,
                "form_error": "Please submit the form on homepage.",
            },
        )

    if is_htmx:
        course_slug = request.GET.get("course")
        if course_slug:
            if course_slug == "__clear__":
                return render(request, "public/partials/course_placeholder.html")
            course = _get_course(course_slug)
            if not course:
                raise Http404("Course not found")
            return render(
                request, "public/partials/course_detail.html", {"course": course}
            )

        return render(
            request,
            "public/partials/home_content.html",
            {"courses": COURSES, "stats": STATS},
        )

    return render(request, "public/home.html", {"courses": COURSES, "stats": STATS})


# ============================================================
# Shared helpers
# ============================================================

STUDENT_SORT_MAP = {
    "name": "full_name",
    "email": "email",
    "phone": "phone",
    "level": "level",
    "status": "status",
    "created": "created_at",
    "updated": "updated_at",
}
TEACHER_SORT_MAP = {
    "name": "full_name",
    "email": "email",
    "phone": "phone",
    "status": "status",
    "salary": "salary",
    "start": "start_date",
    "created": "created_at",
}
DEFAULT_SORT = "-created"
DEFAULT_TEACHER_SORT = "name"


def _is_htmx(request: HttpRequest) -> bool:
    header = request.headers.get("HX-Request") if hasattr(request, "headers") else None
    return str(header).lower() == "true"


def _safe_next_url(request: HttpRequest) -> str | None:
    nxt_raw = request.POST.get("next") or request.GET.get("next")
    nxt = str(nxt_raw) if nxt_raw else None
    if not nxt:
        return None
    if url_has_allowed_host_and_scheme(
        nxt, allowed_hosts={*settings.ALLOWED_HOSTS, "127.0.0.1", "localhost"}
    ):
        return nxt
    return None


def _resolve_sorting(params, sort_map, default_sort):
    sort_param = params.get("sort", default_sort) or default_sort
    key = sort_param.lstrip("-")
    direction = "desc" if sort_param.startswith("-") else "asc"
    if key not in sort_map:
        sort_param = default_sort
        key = default_sort.lstrip("-")
        direction = "desc" if default_sort.startswith("-") else "asc"
    field = sort_map[key]
    ordering = [f"-{field}" if direction == "desc" else field, "pk"]
    return sort_param, key, direction, ordering


def _filter_students(params):
    qs = Student.objects.select_related("current_class")
    f = StudentFilter(params, queryset=qs)
    sort_param, key, direction, ordering = _resolve_sorting(
        params, STUDENT_SORT_MAP, DEFAULT_SORT
    )
    return f, f.qs.order_by(*ordering), sort_param, key, direction


def _filter_teachers(params):
    qs = Teacher.objects.all()
    f = TeacherFilter(params, queryset=qs)
    sort_param, key, direction, ordering = _resolve_sorting(
        params, TEACHER_SORT_MAP, DEFAULT_TEACHER_SORT
    )
    return f, f.qs.order_by(*ordering), sort_param, key, direction


def _ensure_group(name: str) -> Group:
    group, _ = Group.objects.get_or_create(name=name)
    return group


def _generate_unique_username(source: str) -> str:
    base = slugify(source) or "user"
    candidate = base
    suffix = 1
    while UserModel.objects.filter(username=candidate).exists():
        candidate = f"{base}{suffix}"
        suffix += 1
    return candidate


def _send_account_email(
    request: HttpRequest | None,
    entity,
    user,
    config: dict[str, str],
) -> None:
    email = getattr(user, "email", "") or ""
    if not email:
        return

    try:
        login_url = resolve_url("account_login")
    except Exception:
        login_url = "/accounts/login/"

    portal_name = config.get("portal_url_name")
    try:
        portal_url = reverse(portal_name) if portal_name else "/"
    except Exception:
        portal_url = "/"

    if request is not None:
        try:
            login_url = request.build_absolute_uri(login_url)
        except Exception:
            pass
        try:
            portal_url = request.build_absolute_uri(portal_url)
        except Exception:
            pass

    subject = _("Thông tin đăng nhập %(role)s") % {"role": config.get("label", "")}
    full_name = getattr(entity, "full_name", "") or user.get_full_name() or user.username
    message = (
        _("Xin chào %(name)s,\n\n") % {"name": full_name}
        + _("Tài khoản %(role)s của bạn đã được tạo trên hệ thống Web English Center.\n")
        % {"role": config.get("label", "")}
        + _("Tên đăng nhập: %(username)s\n") % {"username": user.username}
        + _("Email: %(email)s\n") % {"email": email}
        + _("Mật khẩu tạm thời: %(password)s\n\n")
        % {"password": config.get("default_password", "")}
        + _("Đăng nhập tại: %(login_url)s\n") % {"login_url": login_url}
        + _("Trang dành riêng: %(portal_url)s\n\n") % {"portal_url": portal_url}
        + _(
            "Vui lòng đổi mật khẩu ngay sau lần đăng nhập đầu tiên để đảm bảo an toàn tài khoản.\n\n"
        )
        + _("Trân trọng,\nWeb English Center")
    )
    from_email = getattr(
        settings, "DEFAULT_FROM_EMAIL", "no-reply@webenglishcenter.local"
    )
    try:
        send_mail(subject, message, from_email, [email], fail_silently=False)
    except Exception:
        logger.exception("Không thể gửi email thông tin tài khoản tới %s", email)


def _ensure_account_for_entity(
    entity,
    role_code: str,
    *,
    request: HttpRequest | None = None,
) -> tuple[Any, bool]:
    config = ROLE_CONFIG.get(role_code)
    if not config:
        raise ValueError(f"Unknown role code: {role_code}")

    email = getattr(entity, "email", "") or ""
    email_normalized = str(email).strip().lower()
    if not email_normalized:
        raise ValidationError(
            _("Không thể tạo tài khoản vì thiếu địa chỉ email hợp lệ.")
        )

    user = getattr(entity, "user", None)
    created = False

    if user is None:
        username_source = email_normalized.split("@")[0] or getattr(
            entity, "full_name", ""
        )
        if not username_source:
            username_source = f"user{getattr(entity, 'pk', '') or ''}"
        username = _generate_unique_username(username_source)
        user = UserModel.objects.create_user(
            username=username,
            email=email_normalized,
            password=config["default_password"],
            first_name=getattr(entity, "first_name", "") or "",
            last_name=getattr(entity, "last_name", "") or "",
        )
        created = True
    else:
        updated_fields: list[str] = []
        if user.email != email_normalized:
            user.email = email_normalized
            updated_fields.append("email")

        first_name = getattr(entity, "first_name", "") or ""
        last_name = getattr(entity, "last_name", "") or ""
        if first_name and user.first_name != first_name:
            user.first_name = first_name
            updated_fields.append("first_name")
        if last_name and user.last_name != last_name:
            user.last_name = last_name
            updated_fields.append("last_name")

        if updated_fields:
            user.save(update_fields=updated_fields)

    group = _ensure_group(config["group"])
    user.groups.add(group)

    if not user.is_active:
        user.is_active = True
        user.save(update_fields=["is_active"])

    if getattr(entity, "user_id", None) != user.pk:
        entity.user = user
        entity.save(update_fields=["user", "updated_at"])

    if created:
        _send_account_email(request, entity, user, config)

    return user, created


def _delete_user_if_orphan(user) -> None:
    if user is None:
        return
    if Student.objects.filter(user=user).exists():
        return
    if Teacher.objects.filter(user=user).exists():
        return
    if FinancialManager.objects.filter(user=user).exists():
        return
    user.delete()


def _target_by_role(request: HttpRequest) -> str:
    """Resolve post-login redirect target based on user roles."""
    user = request.user
    try:
        if user.is_superuser or user.is_staff:
            return cast(str, reverse("adminpanel:home"))
        if user.groups.filter(name__iexact="finance").exists():
            return cast(str, reverse("finance:home"))
        if user.groups.filter(name__iexact="teacher").exists():
            return cast(str, reverse("teacher:home"))
        if user.groups.filter(name__iexact="student").exists():
            return cast(str, reverse("student:home"))
    except Exception:
        pass
    return cast(str, resolve_url(getattr(settings, "LOGIN_REDIRECT_URL", "/")))


class RoleRequiredMixin(LoginRequiredMixin):
    role_group: str = ""

    def has_portal_access(self, user) -> bool:
        if user.is_superuser or user.is_staff:
            return True
        if not self.role_group:
            return False
        return user.groups.filter(name__iexact=self.role_group).exists()

    def dispatch(
        self, request: HttpRequest, *args: Any, **kwargs: Any
    ) -> HttpResponse:
        if not self.has_portal_access(request.user):
            return HttpResponseForbidden(_("Bạn không có quyền truy cập trang này."))
        return super().dispatch(request, *args, **kwargs)


class AdminDashboardView(LoginRequiredMixin, View):
    template_name = "dashboard/admin/index.html"
    partials: dict[str, dict[str, str]] = {

    "overview": {
        "template": "dashboard/admin/partials/overview.html",
        "label": "Overview",
        "title": "Center overview",
        "icon": '<i class="fas fa-house"></i>',
    },
    "activities": {
        "template": "dashboard/admin/partials/activities.html",
        "label": "Activities",
        "title": "Recent activity",
        "icon": '<i class="fas fa-wave-square"></i>',
    },
    "students": {
        "template": "dashboard/admin/partials/students.html",
        "label": "Students",
        "title": "Student management",
        "icon": '<i class="fas fa-users"></i>',
    },
    "teachers": {
        "template": "dashboard/admin/partials/teachers.html",
        "label": "Teachers",
        "title": "Teacher management",
        "icon": '<i class="fas fa-chalkboard-user"></i>',
    },
    "finance-staff": {
        "template": "dashboard/admin/partials/finance_staff.html",
        "label": "Finance team",
        "title": "Finance team",
        "icon": '<i class="fas fa-user-shield"></i>',
    },
    "courses": {
        "template": "dashboard/admin/partials/courses.html",
        "label": "Courses",
        "title": "Course catalogue",
        "icon": '<i class="fas fa-layer-group"></i>',
    },
    "classes": {
        "template": "dashboard/admin/partials/classes.html",
        "label": "Classes",
        "title": "Class management",
        "icon": '<i class="fas fa-school"></i>',
    },
    "schedule": {
        "template": "dashboard/admin/partials/schedule.html",
        "label": "Schedule",
        "title": "Schedule planning",
        "icon": '<i class="fas fa-calendar-alt"></i>',
    },
    "finance": {
        "template": "dashboard/admin/partials/finance.html",
        "label": "Finance",
        "title": "Financial overview",
        "icon": '<i class="fas fa-chart-column"></i>',
    },
}


    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if not request.user.is_staff and not request.user.is_superuser:
            return HttpResponseForbidden(_("Bạn không có quyền truy cập bảng điều khiển quản trị."))
        return super().dispatch(request, *args, **kwargs)

    @staticmethod
    def _format_currency(value: Decimal | float | int | None) -> str:
        if value is None:
            value = Decimal("0")
        if not isinstance(value, Decimal):
            value = Decimal(str(value))
        quantized = value if value == value.to_integral() else value.quantize(Decimal("0.01"))
        pattern = ",.0f" if quantized == quantized.to_integral() else ",.2f"
        return f"{format(quantized, pattern)} đ"

    @staticmethod
    def _percentage_change(current: Decimal | float | int, previous: Decimal | float | int) -> float:
        previous_value = float(previous)
        current_value = float(current)
        if previous_value == 0:
            return 100.0 if current_value > 0 else 0.0
        return ((current_value - previous_value) / previous_value) * 100

    @staticmethod
    def _percentage(value: Decimal | float | int, total: Decimal | float | int) -> float:
        total_value = float(total)
        if total_value == 0:
            return 0.0
        return float(value) / total_value * 100

    @staticmethod
    def _day_labels(days: list[int]) -> str:
        label_map = {
            0: "Mon",
            1: "Tue",
            2: "Wed",
            3: "Thu",
            4: "Fri",
            5: "Sat",
            6: "Sun",
        }
        return ", ".join(label_map.get(day, f"Day {day + 1}") for day in days) if days else "Updating"

    def _build_context(self, section: str, request: HttpRequest) -> dict[str, Any]:
        now = timezone.now()
        today = now.date()
        month_start = today.replace(day=1)
        prev_month_end = month_start - timedelta(days=1)
        prev_month_start = prev_month_end.replace(day=1)
        year_start = today.replace(month=1, day=1)
        previous_year_end = year_start - timedelta(days=1)
        previous_year_start = previous_year_end.replace(month=1, day=1)

        def _month_sequence(end_date: datetime.date, length: int) -> list[datetime.date]:
            months: list[datetime.date] = []
            year = end_date.year
            month = end_date.month
            for _ in range(length):
                months.append(datetime(year, month, 1).date())
                if month == 1:
                    month = 12
                    year -= 1
                else:
                    month -= 1
            months.reverse()
            return months

        month_sequence = _month_sequence(month_start, 12)

        students_total = Student.objects.count()
        students_active = Student.objects.filter(status="Active").count()
        students_completed = Student.objects.filter(status="Completed").count()
        students_pending = Student.objects.filter(status="Pending").count()
        teachers_total = Teacher.objects.count()

        students_created_month = Student.objects.filter(created_at__gte=month_start).count()
        students_created_prev = Student.objects.filter(
            created_at__gte=prev_month_start, created_at__lte=prev_month_end
        ).count()

        registration_start_dt = datetime.combine(month_sequence[0], time.min)
        if timezone.is_naive(registration_start_dt):
            registration_start_dt = timezone.make_aware(registration_start_dt)
        monthly_query = (
            Student.objects.filter(created_at__gte=registration_start_dt)
            .annotate(month=TruncMonth("created_at"))
            .values("month")
            .annotate(count=Count("id"))
        )
        monthly_map = {entry["month"].date(): entry["count"] for entry in monthly_query}
        monthly_labels: list[str] = []
        monthly_counts: list[int] = []
        for month_date in month_sequence:
            monthly_labels.append(month_date.strftime("%b %Y"))
            monthly_counts.append(monthly_map.get(month_date, 0))
        monthly_registration = {
            "labels": monthly_labels,
            "counts": monthly_counts,
        }

        paid_qs = Payment.objects.filter(
            payment_date__isnull=False, status__in=["paid", "partial"]
        )
        revenue_month = paid_qs.filter(payment_date__gte=month_start, payment_date__lte=today).aggregate(
            total=Sum("amount_paid")
        )["total"] or Decimal("0")
        revenue_prev_month = paid_qs.filter(
            payment_date__gte=prev_month_start, payment_date__lte=prev_month_end
        ).aggregate(total=Sum("amount_paid"))["total"] or Decimal("0")
        revenue_year = paid_qs.filter(payment_date__gte=year_start, payment_date__lte=today).aggregate(
            total=Sum("amount_paid")
        )["total"] or Decimal("0")
        revenue_prev_year = paid_qs.filter(
            payment_date__gte=previous_year_start, payment_date__lte=previous_year_end
        ).aggregate(total=Sum("amount_paid"))["total"] or Decimal("0")

        courses_qs = Course.objects.all()
        courses_total = courses_qs.count()
        courses_active = courses_qs.filter(is_active=True).count()
        courses_new = courses_qs.filter(created_at__gte=month_start).count()
        courses_price = courses_qs.aggregate(avg=Avg("price"), max_price=Max("price"))
        courses_with_counts = courses_qs.annotate(
            student_total=Count("students", distinct=True)
        )
        course_enrollment_values = list(
            courses_with_counts.values_list("student_total", flat=True)
        )
        avg_students_value = (
            float(sum(course_enrollment_values)) / len(course_enrollment_values)
            if course_enrollment_values
            else 0.0
        )
        courses_enrollments = int(sum(course_enrollment_values)) if course_enrollment_values else 0

        classes_qs = Class.objects.annotate(
            enrolled=Count("current_students", distinct=True)
        )
        classes_total = classes_qs.count()
        classes_ongoing = classes_qs.filter(status="ongoing").count()
        classes_upcoming = classes_qs.filter(status="upcoming").count()
        class_enrollment_values = list(
            classes_qs.values_list("enrolled", flat=True)
        )
        avg_class_size_value = (
            float(sum(class_enrollment_values)) / len(class_enrollment_values)
            if class_enrollment_values
            else 0.0
        )
        max_class_size_value = max(class_enrollment_values) if class_enrollment_values else 0
        total_capacity = Class.objects.aggregate(total=Sum("max_students"))["total"] or 0
        total_capacity = int(total_capacity) if total_capacity else 0
        total_enrolled = int(sum(class_enrollment_values)) if class_enrollment_values else 0

        finance_managers = FinancialManager.objects.all()
        approval_limits = finance_managers.aggregate(
            max_limit=Max("approval_limit"), avg_limit=Avg("approval_limit")
        )
        finance_sessions = Payment.objects.filter(
            financial_manager__isnull=False, created_at__gte=month_start
        ).count()

        upcoming_schedule_qs = Schedule.objects.select_related("class_group", "class_group__teacher").filter(
            date__gte=today
        ).order_by("date", "start_time")
        upcoming_schedule: list[dict[str, Any]] = []
        schedule_events: list[dict[str, Any]] = []
        for index, schedule in enumerate(upcoming_schedule_qs):
            room_text = schedule.room or "Updating"
            teacher_name = schedule.class_group.teacher.full_name if schedule.class_group.teacher else "Updating"
            start_dt = datetime.combine(schedule.date, schedule.start_time)
            end_dt = datetime.combine(schedule.date, schedule.end_time)
            if timezone.is_naive(start_dt):
                start_dt = timezone.make_aware(start_dt)
            if timezone.is_naive(end_dt):
                end_dt = timezone.make_aware(end_dt)
            schedule_events.append(
                {
                    "title": schedule.class_group.name,
                    "start": start_dt.isoformat(),
                    "end": end_dt.isoformat(),
                    "extendedProps": {"room": room_text, "teacher": teacher_name},
                }
            )
            if index < 6:
                upcoming_schedule.append(
                    {
                        "date": schedule.date,
                        "class_name": schedule.class_group.name,
                        "start_time": schedule.start_time.strftime("%H:%M"),
                        "end_time": schedule.end_time.strftime("%H:%M"),
                        "room": room_text,
                        "teacher": teacher_name,
                        "status": schedule.status,
                        "status_label": schedule.get_status_display(),
                    }
                )


        activities: list[dict[str, Any]] = []
        for student in Student.objects.order_by("-updated_at")[:5]:
            activities.append(
                {
                    "timestamp": student.updated_at,
                    "category": "Students",
                    "title": student.full_name,
                    "description": f"Status: {student.get_status_display()}",
                }
            )
        for teacher in Teacher.objects.order_by("-updated_at")[:5]:
            activities.append(
                {
                    "timestamp": teacher.updated_at,
                    "category": "Teachers",
                    "title": teacher.full_name,
                    "description": f"Classes in charge: {teacher.classes_teaching.count()}",
                }
            )
        for class_group in Class.objects.order_by("-created_at")[:5]:
            activities.append(
                {
                    "timestamp": class_group.created_at,
                    "category": "Classes",
                    "title": class_group.name,
                    "description": f"Status: {class_group.get_status_display()}",
                }
            )
        for payment in Payment.objects.select_related("student", "course").order_by("-created_at")[:5]:
            activities.append(
                {
                    "timestamp": payment.created_at,
                    "category": "Payments",
                    "title": f"{payment.student.full_name} · {payment.course.title}",
                    "description": f"Paid {self._format_currency(payment.amount_paid)} via {payment.get_payment_method_display()}",
                }
            )
        activities.sort(key=lambda item: item["timestamp"], reverse=True)

        scope = request.GET.get("scope")
        if scope == "week":
            scope_start = today - timedelta(days=7)
        elif scope == "month":
            scope_start = today - timedelta(days=30)
        else:
            scope_start = None

        detailed_activities = [
            item
            for item in activities
            if scope_start is None or item["timestamp"].date() >= scope_start
        ][:15]

        recent_payments = []
        for payment in Payment.objects.select_related("student", "course").order_by("-created_at")[:5]:
            recent_payments.append(
                {
                    "created_at": payment.created_at,
                    "type_label": payment.get_payment_method_display(),
                    "subject": f"{payment.student.full_name} · {payment.course.title}",
                    "amount_display": self._format_currency(payment.amount_paid),
                    "status": payment.status,
                    "status_label": payment.get_status_display(),
                }
            )

        top_students = []
        for student in Student.objects.select_related("current_class").prefetch_related("courses").order_by(
            "-updated_at"
        )[:5]:
            course = student.courses.first()
            progress = 100 if student.status == "Completed" else 70 if student.status == "Active" else 30
            top_students.append(
                {
                    "id": student.pk,
                    "full_name": student.full_name,
                    "level": student.level,
                    "featured_course": course.title if course else _("Chưa đăng ký"),
                    "current_class": student.current_class.name if student.current_class else None,
                    "progress": progress,
                    "email": student.email,
                    "phone": student.phone,
                }
            )

        top_teachers = []
        for teacher in Teacher.objects.order_by("-updated_at")[:5]:
            class_count = teacher.classes_teaching.count()
            score = min(5.0, 3.5 + class_count * 0.35)
            top_teachers.append(
                {
                    "id": teacher.pk,
                    "full_name": teacher.full_name,
                    "specialization": teacher.specialization,
                    "class_count": class_count,
                    "start_date": teacher.start_date,
                    "score": score,
                    "email": teacher.email,
                }
            )

        finance_members = [
            {
                "full_name": manager.full_name,
                "department": manager.department,
                "permission_level": manager.permission_level,
                "permission_label": manager.get_permission_level_display(),
                "email": manager.email,
                "phone": manager.phone,
            }
            for manager in finance_managers.order_by("-updated_at")[:5]
        ]

        featured_courses = []
        for course in courses_with_counts.order_by("-student_total", "-created_at")[:3]:
            featured_courses.append(
                {
                    "title": course.title,
                    "level_display": course.get_level_display(),
                    "short_description": (course.description[:110] + "...") if len(course.description) > 110 else course.description,
                    "enrolled": course.student_total,
                    "price_display": self._format_currency(course.price),
                }
            )

        active_classes = []
        for class_group in classes_qs.select_related("course", "teacher").filter(
            status__in=["ongoing", "upcoming"]
        ).order_by("start_date")[:6]:
            active_classes.append(
                {
                    "name": class_group.name,
                    "status_display": class_group.get_status_display(),
                    "course_title": class_group.course.title,
                    "teacher_name": class_group.teacher.full_name if class_group.teacher else None,
                    "start_date": class_group.start_date,
                    "end_date": class_group.end_date,
                    "schedule_summary": self._day_labels(class_group.days_of_week),
                    "enrolled": class_group.enrolled,
                    "capacity": class_group.max_students,
                    "fill_percent": self._percentage(class_group.enrolled, class_group.max_students),
                }
            )

        upcoming_events = [
            {
                "date": item["date"],
                "time": f"{item['start_time']} - {item['end_time']}",
                "title": item["class_name"],
                "owner": item["teacher"] or _("Chưa phân công"),
                "location": item["room"],
            }
            for item in upcoming_schedule[:4]
        ]

        finance_outstanding = Payment.objects.filter(status__in=["pending", "partial"]).aggregate(
            total_due=Sum("total_amount"), total_paid=Sum("amount_paid")
        )
        outstanding_value = (finance_outstanding["total_due"] or Decimal("0")) - (
            finance_outstanding["total_paid"] or Decimal("0")
        )

        context: dict[str, Any] = {
            "stats": {
                "students": students_total,
                "student_trend": self._percentage_change(students_created_month, students_created_prev),
                "courses_active": courses_active,
                "courses_total": courses_total,
                "revenue_month": self._format_currency(revenue_month),
                "revenue_trend": self._percentage_change(revenue_month, revenue_prev_month),
                "upcoming_schedules": Schedule.objects.filter(date__gte=today).count(),
                "classes_active": classes_ongoing,
                "revenue_year": self._format_currency(revenue_year),
                "revenue_year_trend": self._percentage_change(revenue_year, revenue_prev_year),
                "retention_rate": self._percentage(students_active, students_total),
                "graduation_rate": self._percentage(students_completed, students_total),
                "revenue_year_value": revenue_year,
            },
            "recent_activities": activities[:6],
            "detailed_activities": detailed_activities,
            "upcoming_events": upcoming_events,
            "upcoming_schedule": upcoming_schedule,
            "monthly_registration": monthly_registration,
            "schedule_events": schedule_events,
            "student_stats": {
                "total": students_total,
                "active": students_active,
                "completed": students_completed,
                "completion_rate": self._percentage(students_completed, students_total),
                "pending": students_pending,
                "consulting": students_pending,
            },
            "top_students": top_students,
            "teacher_stats": {
                "total": teachers_total,
                "active": Teacher.objects.filter(status="Active").count(),
                "on_leave": Teacher.objects.filter(status="OnLeave").count(),
                "load_factor": self._percentage(total_enrolled, total_capacity) if total_capacity else 0,
                "avg_classes": classes_total / teachers_total if teachers_total else 0,
                "satisfaction": 92.0,
            },
            "top_teachers": top_teachers,
            "finance_staff": {
                "total": finance_managers.count(),
                "managers": finance_managers.filter(permission_level__in=["senior", "director"]).count(),
                "max_limit": self._format_currency(approval_limits["max_limit"] or Decimal("0")),
                "avg_limit": self._format_currency(approval_limits["avg_limit"] or Decimal("0")),
                "sessions_month": finance_sessions,
                "on_time": 96.0,
                "members": finance_members,
            },
            "course_stats": {
                "total": courses_total,
                "active": courses_active,
                "new_courses": courses_new,
                "avg_price": self._format_currency(courses_price["avg"] or Decimal("0")),
                "max_price": self._format_currency(courses_price["max_price"] or Decimal("0")),
                "enrollments": courses_enrollments,
                "avg_students": avg_students_value,
            },
            "featured_courses": featured_courses,
            "class_stats": {
                "total": classes_total,
                "ongoing": classes_ongoing,
                "upcoming": classes_upcoming,
                "avg_size": avg_class_size_value,
                "max_size": max_class_size_value,
                "fill_rate": self._percentage(total_enrolled, total_capacity),
            },
            "active_classes": active_classes,
            "finance_summary": {
                "income_month": self._format_currency(revenue_month),
                "income_trend": self._percentage_change(revenue_month, revenue_prev_month),
                "expense_month": self._format_currency(Decimal("0")),
                "expense_trend": 0.0,
                "net_income": self._format_currency(revenue_month),
                "margin": self._percentage(revenue_month, revenue_month) if revenue_month else 0.0,
                "outstanding": self._format_currency(outstanding_value),
            },
            "recent_payments": recent_payments,
        }

        return context

    def get(self, request: HttpRequest, section: str | None = None) -> HttpResponse:
        section_slug = section or "overview"
        meta = self.partials.get(section_slug)
        if not meta:
            raise Http404(_("Không tìm thấy khu vực quản trị."))

        context = self._build_context(section_slug, request)

        if section:
            return render(request, meta["template"], context)

        context.update(
            {
                "admin_sections": [
                    {
                        "slug": slug,
                        "label": data["label"],
                        "icon": data["icon"],
                        "title": data["title"],
                    }
                    for slug, data in self.partials.items()
                ],
                "current_section": section_slug,
                "current_title": meta["title"],
                "current_section_label": meta["label"],
                "initial_partial": meta["template"],
            }
        )
        return render(request, self.template_name, context)


# ============================================================
# Admin dashboard HTMX endpoints
# ============================================================


class AdminPermissionRequiredMixin(LoginRequiredMixin):
    """Ensure HTMX endpoints are limited to staff and superusers."""

    permission_message = _("Bạn không có quyền thực hiện tác vụ này.")

    def dispatch(
        self, request: HttpRequest, *args: Any, **kwargs: Any
    ) -> HttpResponse:
        if not request.user.is_staff and not request.user.is_superuser:
            return HttpResponseForbidden(self.permission_message)
        return super().dispatch(request, *args, **kwargs)


class AdminEntityListView(AdminPermissionRequiredMixin, View):
    model = None
    template_name: str = ""
    context_object_name: str = ""
    ordering: tuple[str, ...] | None = ("-created_at",)
    limit: int | None = 12

    def get_queryset(self):
        if self.model is None:
            raise ValueError("model must be defined.")
        qs = self.model._default_manager.all()
        if self.ordering:
            qs = qs.order_by(*self.ordering)
        if self.limit:
            qs = qs[: self.limit]
        return qs

    def get_extra_context(self) -> dict[str, Any]:
        return {}

    def get_context_data(self) -> dict[str, Any]:
        if self.model is None:
            raise ValueError("model must be defined.")
        context: dict[str, Any] = {
            self.context_object_name: self.get_queryset(),
            "total_count": self.model._default_manager.count(),
            "limit": self.limit,
        }
        context.update(self.get_extra_context())
        return context

    def get(
        self, request: HttpRequest, *args: Any, **kwargs: Any
    ) -> HttpResponse:
        return render(request, self.template_name, self.get_context_data())


class AdminModalMixin(AdminPermissionRequiredMixin):
    template_name: str = ""
    success_event: str = ""
    modal_title: str = ""
    submit_label: str = ""
    submit_icon: str | None = None
    modal_icon: str | None = None

    def render_modal(
        self, request: HttpRequest, context: dict[str, Any], status: int = 200
    ) -> HttpResponse:
        if not self.template_name:
            raise ValueError("template_name must be defined.")
        context.setdefault("modal_title", self.modal_title)
        if self.submit_label:
            context.setdefault("submit_label", self.submit_label)
        if self.submit_icon:
            context.setdefault("submit_icon", self.submit_icon)
        if self.modal_icon:
            context.setdefault("modal_icon", self.modal_icon)
        context.setdefault("form_action", request.path)
        return render(request, self.template_name, context, status=status)

    def success_response(
        self, extra_events: dict[str, Any] | None = None
    ) -> HttpResponse:
        events: dict[str, Any] = {"admin-modal-close": True}
        if self.success_event:
            events[self.success_event] = True
        if extra_events:
            events.update(extra_events)
        response = HttpResponse(status=204)
        response["HX-Trigger"] = json.dumps(events)
        return response


class AdminEntityFormView(AdminModalMixin, View):
    form_class = None
    object = None
    intro_text: str | None = None

    def get_object(self):
        return self.object

    def get_form_kwargs(self) -> dict[str, Any]:
        kwargs: dict[str, Any] = {}
        obj = self.get_object()
        if obj is not None:
            kwargs["instance"] = obj
        return kwargs

    def get_context_data(self, *, form) -> dict[str, Any]:
        context = {"form": form}
        if self.intro_text:
            context["intro_text"] = self.intro_text
        return context

    def get(
        self, request: HttpRequest, *args: Any, **kwargs: Any
    ) -> HttpResponse:
        self.object = self.get_object()
        form = self.form_class(**self.get_form_kwargs())
        context = self.get_context_data(form=form)
        return self.render_modal(request, context)

    def post(
        self, request: HttpRequest, *args: Any, **kwargs: Any
    ) -> HttpResponse:
        self.object = self.get_object()
        form = self.form_class(
            data=request.POST or None,
            files=request.FILES or None,
            **self.get_form_kwargs(),
        )
        if form.is_valid():
            try:
                with transaction.atomic():
                    self.object = form.save()
                    return self.form_valid(form)
            except ValidationError as exc:
                form.add_error(None, exc)
        context = self.get_context_data(form=form)
        return self.render_modal(request, context, status=400)

    def form_valid(self, form) -> HttpResponse:
        return self.success_response()


class AdminEntityDeleteView(AdminModalMixin, View):
    model = None
    template_name = "dashboard/admin/partials/htmx/confirm_delete.html"
    submit_label = _("Xóa")
    submit_icon = "fas fa-trash-alt"
    modal_icon = "fas fa-triangle-exclamation text-danger"
    object_label: str = ""
    object_display_attribute: str = ""
    confirm_message: str | None = None

    def get_object(self):
        if self.model is None:
            raise ValueError("model must be defined.")
        return get_object_or_404(self.model, pk=self.kwargs["pk"])

    def get_display_value(self, obj) -> str:
        if self.object_display_attribute:
            value = getattr(obj, self.object_display_attribute, None)
            if value:
                return str(value)
        return str(obj)

    def get_context_data(self, obj) -> dict[str, Any]:
        label = self.object_label or obj._meta.verbose_name
        display = self.get_display_value(obj)
        message = (
            self.confirm_message % {"name": display}
            if self.confirm_message
            else _("Bạn có chắc chắn muốn xóa %(name)s?") % {"name": display}
        )
        return {
            "object": obj,
            "object_label": label,
            "display_value": display,
            "confirm_message": message,
        }

    def get(
        self, request: HttpRequest, *args: Any, **kwargs: Any
    ) -> HttpResponse:
        obj = self.get_object()
        context = self.get_context_data(obj)
        context.setdefault(
            "modal_title",
            self.modal_title
            or _("Xóa %(object_label)s")
            % {"object_label": context["object_label"].lower()},
        )
        return self.render_modal(request, context)

    def post(
        self, request: HttpRequest, *args: Any, **kwargs: Any
    ) -> HttpResponse:
        obj = self.get_object()
        self.perform_delete(obj)
        return self.success_response()

    def perform_delete(self, obj) -> None:
        obj.delete()


class AdminStudentListView(AdminEntityListView):
    model = Student
    template_name = "dashboard/admin/partials/htmx/student_list.html"
    context_object_name = "students"
    limit = 12

    def get_queryset(self):
        qs = Student.objects.select_related("current_class").prefetch_related("courses")
        if self.ordering:
            qs = qs.order_by(*self.ordering)
        if self.limit:
            qs = qs[: self.limit]
        return qs

    def get_extra_context(self) -> dict[str, Any]:
        return {
            "active_count": Student.objects.filter(status="Active").count(),
            "pending_count": Student.objects.filter(status="Pending").count(),
        }


class AdminStudentCreateView(AdminEntityFormView):
    form_class = StudentForm
    template_name = "dashboard/admin/partials/htmx/student_form.html"
    page_template_name = "dashboard/admin/partials/htmx/student_form_page.html"
    page_target = "students-section"
    success_event = "refresh-students"
    modal_title = _("Thêm học viên")
    submit_label = _("Lưu học viên")
    submit_icon = "fas fa-save"
    modal_icon = "fas fa-user-graduate text-primary"
    panel_icon = "fas fa-user-plus text-primary"
    intro_text = _("Điền thông tin học viên để thêm vào hệ thống.")

    def _is_page_mode(self) -> bool:
        target = self.request.headers.get("HX-Target") if hasattr(self, "request") else None
        return self.page_target and target == self.page_target

    def get_template_names(self):
        if self._is_page_mode():
            return [self.page_template_name]
        return [self.template_name]

    def get_object(self):
        return None

    def form_valid(self, form):
        try:
            _ensure_account_for_entity(self.object, "student", request=self.request)
        except ValidationError as exc:
            form.add_error(None, exc)
            context = self.get_context_data(form=form)
            return self.render_modal(self.request, context, status=400)
        return super().form_valid(form)

    def get_context_data(self, *, form) -> dict[str, Any]:
        context = super().get_context_data(form=form)
        context.update(
            {
                "is_update": False,
                "entity_label": _("Học viên"),
                "panel_title": self.modal_title,
                "panel_icon": self.panel_icon,
                "submit_label": self.submit_label,
            }
        )
        return context

    def render_modal(
        self, request: HttpRequest, context: dict[str, Any], status: int = 200
    ) -> HttpResponse:
        template = self.page_template_name if self._is_page_mode() else self.template_name
        context.setdefault("modal_title", self.modal_title)
        if self.submit_label:
            context.setdefault("submit_label", self.submit_label)
        if self.submit_icon:
            context.setdefault("submit_icon", self.submit_icon)
        if self.modal_icon:
            context.setdefault("modal_icon", self.modal_icon)
        context.setdefault("form_action", request.path)
        return render(request, template, context, status=status)

    def success_response(
        self, extra_events: dict[str, Any] | None = None
    ) -> HttpResponse:
        events: dict[str, Any] = {self.success_event: True}
        response = HttpResponse(status=204)
        if self._is_page_mode():
            response["HX-Redirect"] = reverse("adminpanel:section", kwargs={"section": "students"})
        else:
            events["student-form-close"] = True
        if extra_events:
            events.update(extra_events)
        response["HX-Trigger"] = json.dumps(events)
        return response


class AdminStudentUpdateView(AdminEntityFormView):
    form_class = StudentForm
    template_name = "dashboard/admin/partials/htmx/student_form.html"
    page_template_name = "dashboard/admin/partials/htmx/student_form_page.html"
    page_target = "students-section"
    success_event = "refresh-students"
    modal_title = _("Cập nhật học viên")
    submit_label = _("Lưu thay đổi")
    submit_icon = "fas fa-pen"
    modal_icon = "fas fa-user-graduate text-primary"
    panel_icon = "fas fa-user-pen text-primary"
    intro_text = _("Cập nhật thông tin học viên và lưu thay đổi.")

    def _is_page_mode(self) -> bool:
        target = self.request.headers.get("HX-Target") if hasattr(self, "request") else None
        return self.page_target and target == self.page_target

    def get_template_names(self):
        if self._is_page_mode():
            return [self.page_template_name]
        return [self.template_name]

    def get_object(self):
        if self.object is None:
            self.object = get_object_or_404(
                Student.objects.select_related("current_class"),
                pk=self.kwargs["pk"],
            )
        return self.object

    def form_valid(self, form):
        try:
            _ensure_account_for_entity(self.object, "student", request=self.request)
        except ValidationError as exc:
            form.add_error(None, exc)
            context = self.get_context_data(form=form)
            return self.render_modal(self.request, context, status=400)
        return super().form_valid(form)

    def get_context_data(self, *, form) -> dict[str, Any]:
        context = super().get_context_data(form=form)
        context.update(
            {
                "is_update": True,
                "entity_label": _("Học viên"),
                "entity": self.get_object(),
                "panel_title": self.modal_title,
                "panel_icon": self.panel_icon,
                "submit_label": self.submit_label,
            }
        )
        return context

    def render_modal(
        self, request: HttpRequest, context: dict[str, Any], status: int = 200
    ) -> HttpResponse:
        template = self.page_template_name if self._is_page_mode() else self.template_name
        context.setdefault("modal_title", self.modal_title)
        if self.submit_label:
            context.setdefault("submit_label", self.submit_label)
        if self.submit_icon:
            context.setdefault("submit_icon", self.submit_icon)
        if self.modal_icon:
            context.setdefault("modal_icon", self.modal_icon)
        context.setdefault("form_action", request.path)
        return render(request, template, context, status=status)

    def success_response(
        self, extra_events: dict[str, Any] | None = None
    ) -> HttpResponse:
        events: dict[str, Any] = {self.success_event: True}
        response = HttpResponse(status=204)
        if self._is_page_mode():
            response["HX-Redirect"] = reverse("adminpanel:section", kwargs={"section": "students"})
        else:
            events["student-form-close"] = True
        if extra_events:
            events.update(extra_events)
        response["HX-Trigger"] = json.dumps(events)
        return response


class AdminStudentDeleteView(AdminEntityDeleteView):
    model = Student
    success_event = "refresh-students"
    modal_title = _("Xóa học viên")
    object_label = _("Học viên")
    object_display_attribute = "full_name"
    confirm_message = _(
        "Bạn có chắc chắn muốn xóa học viên %(name)s? Hành động này không thể hoàn tác."
    )


class AdminTeacherListView(AdminEntityListView):
    model = Teacher
    template_name = "dashboard/admin/partials/htmx/teacher_list.html"
    context_object_name = "teachers"
    limit = 12

    def get_queryset(self):
        qs = Teacher.objects.prefetch_related("classes_teaching")
        if self.ordering:
            qs = qs.order_by(*self.ordering)
        if self.limit:
            qs = qs[: self.limit]
        return qs

    def get_extra_context(self) -> dict[str, Any]:
        return {
            "active_count": Teacher.objects.filter(status="Active").count(),
            "inactive_count": Teacher.objects.exclude(status="Active").count(),
        }


class AdminTeacherCreateView(AdminEntityFormView):
    form_class = TeacherForm
    template_name = "dashboard/admin/partials/htmx/modal_form.html"
    page_template_name = "dashboard/admin/partials/htmx/teacher_form_page.html"
    page_target = "teachers-section"
    success_event = "refresh-teachers"
    modal_title = _("Thêm giảng viên")
    submit_label = _("Lưu giảng viên")
    submit_icon = "fas fa-save"
    modal_icon = "fas fa-chalkboard-teacher text-primary"
    panel_icon = "fas fa-person-chalkboard text-primary"
    intro_text = _("Nhập thông tin giảng viên để mời tham gia giảng dạy.")

    def _is_page_mode(self) -> bool:
        target = self.request.headers.get("HX-Target") if hasattr(self, "request") else None
        return self.page_target and target == self.page_target

    def get_template_names(self):
        if self._is_page_mode():
            return [self.page_template_name]
        return [self.template_name]

    def get_object(self):
        return None

    def form_valid(self, form):
        try:
            _ensure_account_for_entity(self.object, "teacher", request=self.request)
        except ValidationError as exc:
            form.add_error(None, exc)
            context = self.get_context_data(form=form)
            return self.render_modal(self.request, context, status=400)
        return super().form_valid(form)

    def get_context_data(self, *, form) -> dict[str, Any]:
        context = super().get_context_data(form=form)
        context.update({"is_update": False, "entity_label": _("Giảng viên"), "panel_title": self.modal_title, "panel_icon": self.panel_icon, "submit_label": self.submit_label})
        return context

    def render_modal(
        self, request: HttpRequest, context: dict[str, Any], status: int = 200
    ) -> HttpResponse:
        template = self.page_template_name if self._is_page_mode() else self.template_name
        context.setdefault("modal_title", self.modal_title)
        if self.submit_label:
            context.setdefault("submit_label", self.submit_label)
        if self.submit_icon:
            context.setdefault("submit_icon", self.submit_icon)
        if self.modal_icon:
            context.setdefault("modal_icon", self.modal_icon)
        context.setdefault("form_action", request.path)
        return render(request, template, context, status=status)

    def success_response(
        self, extra_events: dict[str, Any] | None = None
    ) -> HttpResponse:
        events: dict[str, Any] = {self.success_event: True}
        response = HttpResponse(status=204)
        if self._is_page_mode():
            response["HX-Redirect"] = reverse("adminpanel:section", kwargs={"section": "teachers"})
        else:
            events["admin-modal-close"] = True
        if extra_events:
            events.update(extra_events)
        response["HX-Trigger"] = json.dumps(events)
        return response


class AdminTeacherUpdateView(AdminEntityFormView):
    form_class = TeacherForm
    template_name = "dashboard/admin/partials/htmx/modal_form.html"
    page_template_name = "dashboard/admin/partials/htmx/teacher_form_page.html"
    page_target = "teachers-section"
    success_event = "refresh-teachers"
    modal_title = _("Cập nhật giảng viên")
    submit_label = _("Lưu thay đổi")
    submit_icon = "fas fa-pen"
    modal_icon = "fas fa-chalkboard-teacher text-primary"
    panel_icon = "fas fa-person-chalkboard text-primary"
    intro_text = _("Điều chỉnh thông tin hồ sơ giảng viên.")

    def _is_page_mode(self) -> bool:
        target = self.request.headers.get("HX-Target") if hasattr(self, "request") else None
        return self.page_target and target == self.page_target

    def get_template_names(self):
        if self._is_page_mode():
            return [self.page_template_name]
        return [self.template_name]

    def get_object(self):
        if self.object is None:
            self.object = get_object_or_404(Teacher, pk=self.kwargs["pk"])
        return self.object

    def form_valid(self, form):
        try:
            _ensure_account_for_entity(self.object, "teacher", request=self.request)
        except ValidationError as exc:
            form.add_error(None, exc)
            context = self.get_context_data(form=form)
            return self.render_modal(self.request, context, status=400)
        return super().form_valid(form)

    def get_context_data(self, *, form) -> dict[str, Any]:
        context = super().get_context_data(form=form)
        context.update(
            {
                "is_update": True,
                "entity_label": _("Giảng viên"),
                "entity": self.get_object(),
                "panel_title": self.modal_title,
                "panel_icon": self.panel_icon,
                "submit_label": self.submit_label,
            }
        )
        return context

    def render_modal(
        self, request: HttpRequest, context: dict[str, Any], status: int = 200
    ) -> HttpResponse:
        template = self.page_template_name if self._is_page_mode() else self.template_name
        context.setdefault("modal_title", self.modal_title)
        if self.submit_label:
            context.setdefault("submit_label", self.submit_label)
        if self.submit_icon:
            context.setdefault("submit_icon", self.submit_icon)
        if self.modal_icon:
            context.setdefault("modal_icon", self.modal_icon)
        context.setdefault("form_action", request.path)
        return render(request, template, context, status=status)

    def success_response(
        self, extra_events: dict[str, Any] | None = None
    ) -> HttpResponse:
        events: dict[str, Any] = {self.success_event: True}
        response = HttpResponse(status=204)
        if self._is_page_mode():
            response["HX-Redirect"] = reverse("adminpanel:section", kwargs={"section": "teachers"})
        else:
            events["admin-modal-close"] = True
        if extra_events:
            events.update(extra_events)
        response["HX-Trigger"] = json.dumps(events)
        return response


class AdminTeacherDeleteView(AdminEntityDeleteView):
    model = Teacher
    success_event = "refresh-teachers"
    modal_title = _("Xóa giảng viên")
    object_label = _("Giảng viên")
    object_display_attribute = "full_name"
    confirm_message = _(
        "Bạn có chắc chắn muốn xóa giảng viên %(name)s? Hành động này không thể hoàn tác."
    )

    def perform_delete(self, obj) -> None:
        user = getattr(obj, "user", None)
        obj.delete()
        _delete_user_if_orphan(user)


class AdminFinanceStaffListView(AdminEntityListView):
    model = FinancialManager
    template_name = "dashboard/admin/partials/htmx/finance_list.html"
    context_object_name = "finance_staff"
    limit = 12

    def get_queryset(self):
        qs = FinancialManager.objects.all()
        if self.ordering:
            qs = qs.order_by(*self.ordering)
        if self.limit:
            qs = qs[: self.limit]
        return qs

    def get_extra_context(self) -> dict[str, Any]:
        raw_counts = (
            FinancialManager.objects.values("permission_level")
            .annotate(total=Count("id"))
            .order_by()
        )
        choice_map = dict(FinancialManager.PERMISSION_LEVEL_CHOICES)
        permission_counts = [
            {
                "code": item["permission_level"],
                "label": choice_map.get(item["permission_level"], item["permission_level"]),
                "total": item["total"],
            }
            for item in raw_counts
        ]
        return {
            "active_count": FinancialManager.objects.filter(status="Active").count(),
            "permission_counts": permission_counts,
        }


class AdminFinanceStaffCreateView(AdminEntityFormView):
    form_class = FinancialManagerForm
    template_name = "dashboard/admin/partials/htmx/modal_form.html"
    page_template_name = "dashboard/admin/partials/htmx/finance_form_page.html"
    page_target = "finance-section"
    success_event = "refresh-finance-staff"
    modal_title = _("Thêm nhân viên tài chính")
    submit_label = _("Lưu nhân viên")
    submit_icon = "fas fa-save"
    modal_icon = "fas fa-shield-halved text-primary"
    panel_icon = "fas fa-user-shield text-primary"
    intro_text = _("Tạo hồ sơ mới cho nhân sự phụ trách tài chính.")

    def _is_page_mode(self) -> bool:
        target = self.request.headers.get("HX-Target") if hasattr(self, "request") else None
        return self.page_target and target == self.page_target

    def get_template_names(self):
        if self._is_page_mode():
            return [self.page_template_name]
        return [self.template_name]

    def get_object(self):
        return None

    def form_valid(self, form):
        try:
            _ensure_account_for_entity(self.object, "finance", request=self.request)
        except ValidationError as exc:
            form.add_error(None, exc)
            context = self.get_context_data(form=form)
            return self.render_modal(self.request, context, status=400)
        return super().form_valid(form)

    def get_context_data(self, *, form) -> dict[str, Any]:
        context = super().get_context_data(form=form)
        context.update({"is_update": False, "entity_label": _("Nhân viên tài chính"), "panel_title": self.modal_title, "panel_icon": self.panel_icon, "submit_label": self.submit_label})
        return context

    def render_modal(
        self, request: HttpRequest, context: dict[str, Any], status: int = 200
    ) -> HttpResponse:
        template = self.page_template_name if self._is_page_mode() else self.template_name
        context.setdefault("modal_title", self.modal_title)
        if self.submit_label:
            context.setdefault("submit_label", self.submit_label)
        if self.submit_icon:
            context.setdefault("submit_icon", self.submit_icon)
        if self.modal_icon:
            context.setdefault("modal_icon", self.modal_icon)
        context.setdefault("form_action", request.path)
        return render(request, template, context, status=status)

    def success_response(
        self, extra_events: dict[str, Any] | None = None
    ) -> HttpResponse:
        events: dict[str, Any] = {self.success_event: True}
        response = HttpResponse(status=204)
        if self._is_page_mode():
            response["HX-Redirect"] = reverse("adminpanel:section", kwargs={"section": "finance"})
        else:
            events["admin-modal-close"] = True
        if extra_events:
            events.update(extra_events)
        response["HX-Trigger"] = json.dumps(events)
        return response

class AdminFinanceStaffUpdateView(AdminEntityFormView):
    form_class = FinancialManagerForm
    template_name = "dashboard/admin/partials/htmx/modal_form.html"
    page_template_name = "dashboard/admin/partials/htmx/finance_form_page.html"
    page_target = "finance-section"
    success_event = "refresh-finance-staff"
    modal_title = _("Cập nhật nhân viên tài chính")
    submit_label = _("Lưu thay đổi")
    submit_icon = "fas fa-pen"
    modal_icon = "fas fa-shield-halved text-primary"
    panel_icon = "fas fa-user-shield text-primary"
    intro_text = _("Điều chỉnh quyền và thông tin của nhân viên tài chính.")

    def _is_page_mode(self) -> bool:
        target = self.request.headers.get("HX-Target") if hasattr(self, "request") else None
        return self.page_target and target == self.page_target

    def get_template_names(self):
        if self._is_page_mode():
            return [self.page_template_name]
        return [self.template_name]

    def get_object(self):
        if self.object is None:
            self.object = get_object_or_404(FinancialManager, pk=self.kwargs["pk"])
        return self.object

    def form_valid(self, form):
        try:
            _ensure_account_for_entity(self.object, "finance", request=self.request)
        except ValidationError as exc:
            form.add_error(None, exc)
            context = self.get_context_data(form=form)
            return self.render_modal(self.request, context, status=400)
        return super().form_valid(form)

    def get_context_data(self, *, form) -> dict[str, Any]:
        context = super().get_context_data(form=form)
        context.update(
            {
                "is_update": True,
                "entity_label": _("Nhân viên tài chính"),
                "entity": self.get_object(),
                "panel_title": self.modal_title,
                "panel_icon": self.panel_icon,
                "submit_label": self.submit_label,
            }
        )
        return context

    def render_modal(
        self, request: HttpRequest, context: dict[str, Any], status: int = 200
    ) -> HttpResponse:
        template = self.page_template_name if self._is_page_mode() else self.template_name
        context.setdefault("modal_title", self.modal_title)
        if self.submit_label:
            context.setdefault("submit_label", self.submit_label)
        if self.submit_icon:
            context.setdefault("submit_icon", self.submit_icon)
        if self.modal_icon:
            context.setdefault("modal_icon", self.modal_icon)
        context.setdefault("form_action", request.path)
        return render(request, template, context, status=status)

    def success_response(
        self, extra_events: dict[str, Any] | None = None
    ) -> HttpResponse:
        events: dict[str, Any] = {self.success_event: True}
        response = HttpResponse(status=204)
        if self._is_page_mode():
            response["HX-Redirect"] = reverse("adminpanel:section", kwargs={"section": "finance"})
        else:
            events["admin-modal-close"] = True
        if extra_events:
            events.update(extra_events)
        response["HX-Trigger"] = json.dumps(events)
        return response


class AdminFinanceStaffDeleteView(AdminEntityDeleteView):
    model = FinancialManager
    success_event = "refresh-finance-staff"
    modal_title = _("Xóa nhân viên tài chính")
    object_label = _("Nhân viên tài chính")
    object_display_attribute = "full_name"
    confirm_message = _(
        "Bạn có chắc chắn muốn xóa nhân viên %(name)s khỏi đội ngũ tài chính?"
    )

    def perform_delete(self, obj) -> None:
        user = getattr(obj, "user", None)
        obj.delete()
        _delete_user_if_orphan(user)


class AdminCourseListView(AdminEntityListView):
    model = Course
    template_name = "dashboard/admin/partials/htmx/course_list.html"
    context_object_name = "courses"
    limit = 12

    def get_queryset(self):
        qs = Course.objects.annotate(student_total=Count("students", distinct=True))
        if self.ordering:
            qs = qs.order_by(*self.ordering)
        if self.limit:
            qs = qs[: self.limit]
        return qs

    def get_extra_context(self) -> dict[str, Any]:
        return {
            "active_count": Course.objects.filter(is_active=True).count(),
        }


class AdminCourseCreateView(AdminEntityFormView):
    form_class = CourseForm
    template_name = "dashboard/admin/partials/htmx/modal_form.html"
    page_template_name = "dashboard/admin/partials/htmx/course_form_page.html"
    page_target = "courses-section"
    success_event = "refresh-courses"
    modal_title = _("Thêm khóa học")
    submit_label = _("Lưu khóa học")
    submit_icon = "fas fa-save"
    modal_icon = "fas fa-layer-group text-primary"
    panel_icon = "fas fa-layer-group text-primary"
    intro_text = _("Thiết lập thông tin cơ bản cho khóa học mới.")

    def _is_page_mode(self) -> bool:
        target = self.request.headers.get("HX-Target") if hasattr(self, "request") else None
        return self.page_target and target == self.page_target

    def get_template_names(self):
        if self._is_page_mode():
            return [self.page_template_name]
        return [self.template_name]

    def get_object(self):
        return None

    def get_context_data(self, *, form) -> dict[str, Any]:
        context = super().get_context_data(form=form)
        context.update({"is_update": False, "entity_label": _("Khóa học"), "panel_title": self.modal_title, "panel_icon": self.panel_icon, "submit_label": self.submit_label})
        return context

    def render_modal(
        self, request: HttpRequest, context: dict[str, Any], status: int = 200
    ) -> HttpResponse:
        template = self.page_template_name if self._is_page_mode() else self.template_name
        context.setdefault("modal_title", self.modal_title)
        if self.submit_label:
            context.setdefault("submit_label", self.submit_label)
        if self.submit_icon:
            context.setdefault("submit_icon", self.submit_icon)
        if self.modal_icon:
            context.setdefault("modal_icon", self.modal_icon)
        context.setdefault("form_action", request.path)
        return render(request, template, context, status=status)

    def success_response(
        self, extra_events: dict[str, Any] | None = None
    ) -> HttpResponse:
        events: dict[str, Any] = {self.success_event: True}
        response = HttpResponse(status=204)
        if self._is_page_mode():
            response["HX-Redirect"] = reverse("adminpanel:section", kwargs={"section": "courses"})
        else:
            events["admin-modal-close"] = True
        if extra_events:
            events.update(extra_events)
        response["HX-Trigger"] = json.dumps(events)
        return response


class AdminCourseUpdateView(AdminEntityFormView):
    form_class = CourseForm
    template_name = "dashboard/admin/partials/htmx/modal_form.html"
    page_template_name = "dashboard/admin/partials/htmx/course_form_page.html"
    page_target = "courses-section"
    success_event = "refresh-courses"
    modal_title = _("Cập nhật khóa học")
    submit_label = _("Lưu thay đổi")
    submit_icon = "fas fa-pen"
    modal_icon = "fas fa-layer-group text-primary"
    intro_text = _("Điều chỉnh nội dung và trạng thái khóa học.")

    def get_object(self):
        if self.object is None:
            self.object = get_object_or_404(Course, pk=self.kwargs["pk"])
        return self.object

    def get_context_data(self, *, form) -> dict[str, Any]:
        context = super().get_context_data(form=form)
        context.update(
            {"is_update": True, "entity_label": _("Khóa học"), "entity": self.get_object()}
        )
        return context


class AdminCourseDeleteView(AdminEntityDeleteView):
    model = Course
    success_event = "refresh-courses"
    modal_title = _("Xóa khóa học")
    object_label = _("Khóa học")
    object_display_attribute = "title"
    confirm_message = _(
        "Bạn có chắc chắn muốn xóa khóa học %(name)s? Các lớp liên quan có thể bị ảnh hưởng."
    )


class AdminClassListView(AdminEntityListView):
    model = Class
    template_name = "dashboard/admin/partials/htmx/class_list.html"
    context_object_name = "classes"
    limit = 12
    ordering = ("-start_date",)

    def get_queryset(self):
        qs = Class.objects.select_related("course", "teacher")
        if self.ordering:
            qs = qs.order_by(*self.ordering)
        if self.limit:
            qs = qs[: self.limit]
        return qs

    def get_extra_context(self) -> dict[str, Any]:
        return {
            "upcoming_count": Class.objects.filter(status="upcoming").count(),
            "ongoing_count": Class.objects.filter(status="ongoing").count(),
        }


class AdminClassCreateView(AdminEntityFormView):
    form_class = ClassForm
    template_name = "dashboard/admin/partials/htmx/modal_form.html"
    page_template_name = "dashboard/admin/partials/htmx/class_form_page.html"
    page_target = "classes-section"
    success_event = "refresh-classes"
    modal_title = _("Tạo lớp học")
    submit_label = _("Lưu lớp học")
    submit_icon = "fas fa-save"
    modal_icon = "fas fa-school text-primary"
    panel_icon = "fas fa-school text-primary"
    intro_text = _("Thiết lập thời gian, giáo viên và chỉ tiêu cho lớp học mới.")

    def _is_page_mode(self) -> bool:
        target = self.request.headers.get("HX-Target") if hasattr(self, "request") else None
        return self.page_target and target == self.page_target

    def get_template_names(self):
        if self._is_page_mode():
            return [self.page_template_name]
        return [self.template_name]

    def get_object(self):
        return None

    def get_context_data(self, *, form) -> dict[str, Any]:
        context = super().get_context_data(form=form)
        context.update({"is_update": False, "entity_label": _("Lớp học"), "panel_title": self.modal_title, "panel_icon": self.panel_icon, "submit_label": self.submit_label})
        return context

    def render_modal(
        self, request: HttpRequest, context: dict[str, Any], status: int = 200
    ) -> HttpResponse:
        template = self.page_template_name if self._is_page_mode() else self.template_name
        context.setdefault("modal_title", self.modal_title)
        if self.submit_label:
            context.setdefault("submit_label", self.submit_label)
        if self.submit_icon:
            context.setdefault("submit_icon", self.submit_icon)
        if self.modal_icon:
            context.setdefault("modal_icon", self.modal_icon)
        context.setdefault("form_action", request.path)
        return render(request, template, context, status=status)

    def success_response(
        self, extra_events: dict[str, Any] | None = None
    ) -> HttpResponse:
        events: dict[str, Any] = {self.success_event: True}
        response = HttpResponse(status=204)
        if self._is_page_mode():
            response["HX-Redirect"] = reverse("adminpanel:section", kwargs={"section": "classes"})
        else:
            events["admin-modal-close"] = True
        if extra_events:
            events.update(extra_events)
        response["HX-Trigger"] = json.dumps(events)
        return response


class AdminClassUpdateView(AdminEntityFormView):
    form_class = ClassForm
    template_name = "dashboard/admin/partials/htmx/modal_form.html"
    page_template_name = "dashboard/admin/partials/htmx/class_form_page.html"
    page_target = "classes-section"
    success_event = "refresh-classes"
    modal_title = _("Cập nhật lớp học")
    submit_label = _("Lưu thay đổi")
    submit_icon = "fas fa-pen"
    modal_icon = "fas fa-school text-primary"
    intro_text = _("Điều chỉnh lịch trình hoặc thông tin lớp học.")

    def get_object(self):
        if self.object is None:
            self.object = get_object_or_404(
                Class.objects.select_related("course", "teacher"), pk=self.kwargs["pk"]
            )
        return self.object

    def get_context_data(self, *, form) -> dict[str, Any]:
        context = super().get_context_data(form=form)
        context.update(
            {"is_update": True, "entity_label": _("Lớp học"), "entity": self.get_object()}
        )
        return context


class AdminClassDeleteView(AdminEntityDeleteView):
    model = Class
    success_event = "refresh-classes"
    modal_title = _("Xóa lớp học")
    object_label = _("Lớp học")
    object_display_attribute = "name"
    confirm_message = _(
        "Bạn có chắc chắn muốn xóa lớp %(name)s? Các lịch học liên quan sẽ bị ảnh hưởng."
    )


# ============================================================
# CRUD helpers (preserve ?return=... query)
# ============================================================


class QueryStringMixin:
    request: HttpRequest  # make mypy aware of the .request attribute

    return_param: str = "return"
    success_list_url: str = "students:list"

    def get_return_query_raw(self) -> str:
        if self.request.method == "POST":
            val: str | None = self.request.POST.get("return_url")
            return val or ""
        raw: str | None = self.request.GET.get(self.return_param)
        return unquote_plus(raw) if raw else ""

    def get_success_url(self) -> str:
        base: str = reverse(self.success_list_url)
        query: str = self.get_return_query_raw()
        return f"{base}?{query}" if query else base

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        ctx: dict[str, Any] = super().get_context_data(**kwargs)  # type: ignore[misc]
        raw: str = self.get_return_query_raw()
        ctx.setdefault("return_query", raw)
        ctx.setdefault("return_query_encoded", quote_plus(raw) if raw else "")
        ctx.setdefault("list_url", reverse(self.success_list_url))
        return ctx


# ============================================================
# Dashboard: Students
# ============================================================


class StudentListView(ListView):
    template_name = "dashboard/students/student_list.html"
    context_object_name = "students"
    paginate_by = 10
    filterset: StudentFilter
    sort_param = DEFAULT_SORT
    sort_field = DEFAULT_SORT.lstrip("-")
    sort_direction = "desc"
    _page_size = paginate_by

    def get_queryset(self):
        f, qs, sort_param, sort_field, sort_direction = _filter_students(
            self.request.GET
        )
        self.filterset = f
        self.sort_param = sort_param
        self.sort_field = sort_field
        self.sort_direction = sort_direction
        return qs

    def get_paginate_by(self, queryset):
        page_size = self.request.GET.get("page_size")
        if page_size and page_size.isdigit():
            size = max(1, min(100, int(page_size)))
            self._page_size = size
            return size
        self._page_size = self.paginate_by
        return super().get_paginate_by(queryset)

    def _build_export_url(self, fmt: str) -> str:
        params = self.request.GET.copy()
        params.pop("page", None)
        params["format"] = fmt
        q = params.urlencode()
        base = reverse("students:export")
        return f"{base}?{q}" if q else base

    def _build_sort_links(self):
        links = {}
        for key in ("name", "email", "level", "status", "created"):
            links[key] = (
                f"-{key}"
                if (key == self.sort_field and self.sort_direction == "asc")
                else key
            )
        return links

    def _build_action_url(self, name: str, return_query_encoded: str) -> str:
        base = reverse(name)
        return f"{base}?return={return_query_encoded}" if return_query_encoded else base

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        params = self.request.GET.copy()

        pagination_params = params.copy()
        pagination_params.pop("page", None)
        pagination_query = pagination_params.urlencode()

        base_query_params = pagination_params.copy()
        base_query_params.pop("sort", None)
        base_query = base_query_params.urlencode()

        full_query = self.request.GET.urlencode()
        return_query = full_query
        return_query_encoded = quote_plus(return_query) if return_query else ""

        ctx.update(
            {
                "filter": getattr(self, "filterset", None),
                "filter_form": getattr(self.filterset, "form", None),
                "current_sort": self.sort_param,
                "current_sort_field": self.sort_field,
                "current_sort_direction": self.sort_direction,
                "sort_links": self._build_sort_links(),
                "base_query": base_query,
                "pagination_query": pagination_query,
                "return_query": return_query,
                "return_query_encoded": return_query_encoded,
                "page_size": self._page_size,
                "page_size_options": [10, 25, 50, 100],
                "export_csv_url": self._build_export_url("csv"),
                "export_xlsx_url": self._build_export_url("xlsx"),
                "create_url": self._build_action_url(
                    "students:create", return_query_encoded
                ),
                "import_url": self._build_action_url(
                    "students:import", return_query_encoded
                ),
                "has_active_filters": any(
                    k not in {"page", "sort", "page_size"} and v
                    for k, v in self.request.GET.items()
                ),
            }
        )
        return ctx


class StudentCreateView(QueryStringMixin, CreateView):
    model = Student
    form_class = StudentForm
    template_name = "dashboard/students/student_form.html"
    success_list_url = "students:list"

    def form_valid(self, form):
        with transaction.atomic():
            self.object = form.save()
            _ensure_account_for_entity(self.object, "student", request=self.request)
        resp = HttpResponseRedirect(self.get_success_url())
        messages.success(self.request, _("Student created successfully."))
        return resp

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.setdefault("title", _("Add student"))
        ctx.setdefault("submit_label", _("Save"))
        return ctx


class StudentUpdateView(QueryStringMixin, UpdateView):
    model = Student
    form_class = StudentForm
    template_name = "dashboard/students/student_form.html"
    success_list_url = "students:list"

    def form_valid(self, form):
        with transaction.atomic():
            self.object = form.save()
            _ensure_account_for_entity(self.object, "student", request=self.request)
        resp = HttpResponseRedirect(self.get_success_url())
        messages.success(self.request, _("Student updated successfully."))
        return resp

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.setdefault("title", _("Update student"))
        ctx.setdefault("submit_label", _("Update"))
        return ctx


class StudentDeleteView(QueryStringMixin, DeleteView):
    model = Student
    template_name = "dashboard/students/student_confirm_delete.html"
    success_list_url = "students:list"

    def delete(self, request, *args, **kwargs):
        resp = super().delete(request, *args, **kwargs)
        messages.success(request, _("Student deleted successfully."))
        return resp


class StudentExportView(View):
    def get(self, request, *args, **kwargs):
        fmt = request.GET.get("format", "csv").lower()
        if fmt not in {"csv", "xlsx"}:
            raise Http404("Unsupported export format.")

        _, qs, _, _, _ = _filter_students(request.GET)
        resource = StudentResource()
        dataset = resource.export(qs)

        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        filename = f"students-{ts}.{fmt}"

        if fmt == "csv":
            response = HttpResponse(dataset.csv, content_type="text/csv")
        else:
            content = dataset.xlsx
            response = HttpResponse(
                content,
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        response["Content-Disposition"] = f"attachment; filename={filename}"
        return response


class StudentImportView(QueryStringMixin, FormView):
    form_class = StudentImportForm
    template_name = "dashboard/students/student_import.html"
    success_list_url = "students:list"

    def form_valid(self, form):
        try:
            dataset = self._load_dataset(form.cleaned_data["file"])
        except ValidationError as exc:
            form.add_error("file", exc)
            return self.form_invalid(form)

        success_count, errors = self._import_dataset(dataset)

        if success_count:
            messages.success(
                self.request,
                _("Imported %(count)d student(s).") % {"count": success_count},
            )

        if errors:
            messages.error(
                self.request,
                _(
                    "Some rows could not be imported. Please review the errors below and try again."
                ),
            )
            ctx = self.get_context_data(form=form, row_errors=errors)
            return self.render_to_response(ctx)

        if not success_count:
            messages.info(self.request, _("No rows were imported."))

        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.setdefault("row_errors", [])
        ctx.setdefault("title", _("Import students"))
        return ctx

    def _load_dataset(self, uploaded) -> Dataset:
        suffix = Path(uploaded.name).suffix.lower()
        content = uploaded.read()
        if suffix == ".csv":
            try:
                text = content.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = content.decode("utf-8")
            dataset = Dataset().load(text, format="csv")
        elif suffix in {".xlsx", ".xls"}:
            dataset = Dataset().load(
                content, format="xlsx" if suffix == ".xlsx" else "xls"
            )
        else:
            raise ValidationError(_("Unsupported file type."))
        return dataset

    def _import_dataset(self, dataset: Dataset):
        allowed = {
            "full_name",
            "gender",
            "birth_date",
            "email",
            "phone",
            "address",
            "level",
            "status",
            "current_class",
            "notes",
        }
        ok = 0
        row_errors = []

        for idx, row in enumerate(dataset.dict, start=2):
            data = {}
            for k, v in row.items():
                if k is None:
                    continue
                k = str(k).strip()
                if k not in allowed:
                    continue
                if v is None:
                    data[k] = ""
                    continue
                if isinstance(v, datetime):
                    data[k] = v.strftime("%d/%m/%Y")
                elif hasattr(v, "strftime"):
                    data[k] = v.strftime("%d/%m/%Y")
                else:
                    s = str(v).strip()
                    data[k] = "" if s.lower() == "nan" else s

            if data.get("birth_date"):
                try:
                    parsed = datetime.strptime(data["birth_date"], "%d/%m/%Y")
                    data["birth_date"] = parsed.strftime("%d/%m/%Y")
                except ValueError:
                    row_errors.append(
                        {
                            "row": idx,
                            "messages": [
                                _("Invalid birth_date format. Expected dd/mm/yyyy.")
                            ],
                        }
                    )
                    continue

            if "level" in data and data["level"]:
                level_map = {value.lower(): value for value, _ in Student.LEVEL_CHOICES}
                data["level"] = level_map.get(data["level"].lower(), data["level"])

            if "status" in data and data["status"]:
                status_map = {
                    value.lower(): value for value, _ in Student.STATUS_CHOICES
                }
                data["status"] = status_map.get(data["status"].lower(), data["status"])

            instance = None
            email = data.get("email", "").strip().lower()
            if email:
                instance = Student.objects.filter(email__iexact=email).first()
            phone = data.get("phone", "").strip()
            if not instance and phone:
                instance = Student.objects.filter(phone=phone).first()

            form = StudentForm(data or None, instance=instance)
            if form.is_valid():
                try:
                    with transaction.atomic():
                        student_obj = form.save()
                        _ensure_account_for_entity(student_obj, "student", request=self.request)
                except (ValidationError, ValueError) as exc:
                    messages_list: list[str] = []
                    if hasattr(exc, "messages"):
                        messages_list.extend(str(msg) for msg in exc.messages)
                    else:
                        messages_list.append(str(exc))
                    row_errors.append({"row": idx, "messages": messages_list})
                    continue
                ok += 1
            else:
                msgs = []
                for field, errs in form.errors.items():
                    label = (
                        form.fields.get(field).label if field in form.fields else field
                    )
                    msgs.append(f"{label}: {', '.join(errs)}")
                row_errors.append({"row": idx, "messages": msgs})

        return ok, row_errors


# ============================================================
# Dashboard: Teachers
# ============================================================


class TeacherListView(ListView):
    template_name = "dashboard/teachers/teacher_list.html"
    context_object_name = "teachers"
    paginate_by = 10
    filterset: TeacherFilter
    sort_param = DEFAULT_TEACHER_SORT
    sort_field = DEFAULT_TEACHER_SORT
    sort_direction = "asc"
    _page_size = paginate_by

    def get_queryset(self):
        f, qs, sort_param, sort_field, sort_direction = _filter_teachers(
            self.request.GET
        )
        self.filterset = f
        self.sort_param = sort_param
        self.sort_field = sort_field
        self.sort_direction = sort_direction
        return qs

    def get_paginate_by(self, queryset):
        page_size = self.request.GET.get("page_size")
        if page_size and page_size.isdigit():
            size = max(1, min(100, int(page_size)))
            self._page_size = size
            return size
        self._page_size = self.paginate_by
        return super().get_paginate_by(queryset)

    def _build_sort_links(self):
        links = {}
        for key in ("name", "email", "status", "salary", "start", "created"):
            links[key] = (
                f"-{key}"
                if (key == self.sort_field and self.sort_direction == "asc")
                else key
            )
        return links

    def _build_action_url(self, name: str, return_query_encoded: str) -> str:
        base = reverse(name)
        return f"{base}?return={return_query_encoded}" if return_query_encoded else base

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        params = self.request.GET.copy()

        pagination_params = params.copy()
        pagination_params.pop("page", None)
        pagination_query = pagination_params.urlencode()

        base_query_params = pagination_params.copy()
        base_query_params.pop("sort", None)
        base_query = base_query_params.urlencode()

        full_query = self.request.GET.urlencode()
        return_query = full_query
        return_query_encoded = quote_plus(return_query) if return_query else ""

        ctx.update(
            {
                "filter": getattr(self, "filterset", None),
                "filter_form": getattr(self.filterset, "form", None),
                "current_sort": self.sort_param,
                "current_sort_field": self.sort_field,
                "current_sort_direction": self.sort_direction,
                "sort_links": self._build_sort_links(),
                "base_query": base_query,
                "pagination_query": pagination_query,
                "return_query": return_query,
                "return_query_encoded": return_query_encoded,
                "page_size": self._page_size,
                "page_size_options": [10, 25, 50, 100],
                "create_url": self._build_action_url(
                    "teachers:create", return_query_encoded
                ),
                "has_active_filters": any(
                    k not in {"page", "sort", "page_size"} and v
                    for k, v in self.request.GET.items()
                ),
            }
        )
        return ctx


class TeacherCreateView(QueryStringMixin, CreateView):
    model = Teacher
    form_class = TeacherForm
    template_name = "dashboard/teachers/teacher_form.html"
    success_list_url = "teachers:list"

    def form_valid(self, form):
        with transaction.atomic():
            self.object = form.save()
            _ensure_account_for_entity(self.object, "teacher", request=self.request)
        resp = HttpResponseRedirect(self.get_success_url())
        messages.success(self.request, _("Teacher created successfully."))
        return resp

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.setdefault("title", _("Add teacher"))
        ctx.setdefault("submit_label", _("Save"))
        ctx.setdefault("enable_currency_mask", True)
        return ctx


class TeacherUpdateView(QueryStringMixin, UpdateView):
    model = Teacher
    form_class = TeacherForm
    template_name = "dashboard/teachers/teacher_form.html"
    success_list_url = "teachers:list"

    def form_valid(self, form):
        with transaction.atomic():
            self.object = form.save()
            _ensure_account_for_entity(self.object, "teacher", request=self.request)
        resp = HttpResponseRedirect(self.get_success_url())
        messages.success(self.request, _("Teacher updated successfully."))
        return resp

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.setdefault("title", _("Update teacher"))
        ctx.setdefault("submit_label", _("Update"))
        ctx.setdefault("enable_currency_mask", True)
        return ctx


class TeacherDeleteView(QueryStringMixin, DeleteView):
    model = Teacher
    template_name = "dashboard/teachers/teacher_confirm_delete.html"
    success_list_url = "teachers:list"

    def delete(self, request, *args, **kwargs):
        teacher = self.get_object()
        user = teacher.user
        self.object = teacher
        resp = super().delete(request, *args, **kwargs)
        _delete_user_if_orphan(user)
        messages.success(request, _("Teacher deleted successfully."))
        return resp


# ============================================================
# Student Portal
# ============================================================


class StudentPortalBaseView(RoleRequiredMixin, TemplateView):
    role_group = "student"
    page_key: str = ""
    template_name: str = ""

    _student_bundle: dict[str, Any] | None = None

    def get_student(self) -> Student | None:
        user = self.request.user
        if not hasattr(user, "student"):
            return None
        try:
            return user.student
        except Student.DoesNotExist:
            return None

    def get_nav_items(self) -> list[dict[str, Any]]:
        return [
            {
                "key": "dashboard",
                "label": _("Trang tổng quan"),
                "icon": "fas fa-gauge",
                "url": reverse("student:home"),
            },
            {
                "key": "courses",
                "label": _("Khóa học trực tuyến"),
                "icon": "fas fa-layer-group",
                "url": reverse("student:courses"),
            },
            {
                "key": "classes",
                "label": _("Lịch học & lớp"),
                "icon": "fas fa-calendar-check",
                "url": reverse("student:classes"),
            },
            {
                "key": "exams",
                "label": _("Bài kiểm tra"),
                "icon": "fas fa-clipboard-check",
                "url": reverse("student:exams"),
            },
            {
                "key": "profile",
                "label": _("Trang cá nhân"),
                "icon": "fas fa-user",
                "url": reverse("student:profile"),
            },
        ]

    def _build_student_bundle(self, student: Student) -> dict[str, Any]:
        if self._student_bundle is not None:
            return self._student_bundle

        today = timezone.localdate()
        payments = list(
            student.payments.select_related("course", "class_enrolled").order_by(
                "-created_at"
            )
        )
        courses: list[dict[str, Any]] = []
        class_ids: set[int] = set()
        total_sessions = 0
        total_completed = 0
        total_due = Decimal("0")
        total_paid = Decimal("0")
        skill_counts = {"listening": 0, "speaking": 0, "reading": 0, "writing": 0}
        lessons_map: dict[int, list[Lesson]] = {}

        for payment in payments:
            course = payment.course
            class_group = payment.class_enrolled or student.current_class
            schedule_qs = (
                Schedule.objects.filter(class_group=class_group)
                if class_group
                else Schedule.objects.none()
            )
            schedule_qs = schedule_qs.order_by("date", "start_time")
            total = schedule_qs.count()
            completed = schedule_qs.filter(status="completed").count()
            total_sessions += total
            total_completed += completed
            next_session = (
                schedule_qs.filter(date__gte=today)
                .order_by("date", "start_time")
                .first()
                if class_group
                else None
            )
            due_amount = payment.total_amount or Decimal("0")
            paid_amount = payment.amount_paid or Decimal("0")
            outstanding = due_amount - paid_amount
            if outstanding < 0:
                outstanding = Decimal("0")
            total_due += due_amount
            total_paid += paid_amount

            lessons_list: list[Lesson] = []
            if class_group:
                class_ids.add(class_group.id)
                lessons_list = list(
                    Lesson.objects.filter(class_group=class_group).order_by(
                        "order", "created_at"
                    )
                )
                lessons_map[class_group.id] = lessons_list
                for lesson in lessons_list:
                    normalized = slugify(lesson.title or "")
                    topics_norm = (
                        slugify(getattr(lesson, "topics", "") or "")
                        if hasattr(lesson, "topics")
                        else ""
                    )
                    haystack = f"{normalized} {topics_norm}"
                    if any(keyword in haystack for keyword in ("nghe", "listening")):
                        skill_counts["listening"] += 1
                    if any(keyword in haystack for keyword in ("noi", "speaking", "conversation")):
                        skill_counts["speaking"] += 1
                    if any(keyword in haystack for keyword in ("doc", "reading")):
                        skill_counts["reading"] += 1
                    if any(keyword in haystack for keyword in ("viet", "writing", "essay")):
                        skill_counts["writing"] += 1

            progress = int(round((completed / total) * 100)) if total else 0
            courses.append(
                {
                    "course": course,
                    "course_title": course.title,
                    "level_display": course.get_level_display(),
                    "class": class_group,
                    "class_name": class_group.name if class_group else None,
                    "progress": progress,
                    "next_session": next_session,
                    "status_display": payment.get_status_display(),
                    "due_date": payment.due_date,
                    "outstanding": outstanding,
                    "lessons": lessons_list,
                }
            )

        class_ids_list = list(class_ids)
        schedule_qs = (
            Schedule.objects.filter(class_group_id__in=class_ids_list)
            if class_ids_list
            else Schedule.objects.none()
        )
        schedule_all = list(schedule_qs.order_by("date", "start_time"))
        upcoming_schedule = [
            session
            for session in schedule_all
            if session.date >= today
        ][:5]
        completed_schedule = [
            session for session in schedule_all if session.status == "completed"
        ]

        monthly_progress: dict[str, int] = defaultdict(int)
        for session in completed_schedule:
            label = session.date.strftime("%m/%Y")
            monthly_progress[label] += 1
        monthly_progress_list = [
            {"label": label, "completed": monthly_progress[label]}
            for label in sorted(monthly_progress.keys())
        ]

        class_schedule = defaultdict(list)
        for session in schedule_all:
            class_schedule[session.class_group_id].append(session)

        assignments: list[dict[str, Any]] = []
        if class_ids_list:
            for assignment in (
                Assignment.objects.filter(lesson__class_group_id__in=class_ids_list)
                .select_related("lesson", "lesson__class_group")
                .order_by("due_date")
            ):
                status = "pending"
                if assignment.due_date:
                    if assignment.due_date < timezone.now():
                        status = "overdue"
                    elif assignment.due_date <= timezone.now() + timedelta(days=2):
                        status = "due_soon"
                assignments.append(
                    {
                        "title": assignment.title,
                        "due_date": assignment.due_date,
                        "lesson_title": assignment.lesson.title,
                        "class_name": assignment.lesson.class_group.name,
                        "status": status,
                    }
                )

        exams_qs = (
            Exam.objects.filter(class_group_id__in=class_ids_list)
            .select_related("class_group")
            if class_ids_list
            else Exam.objects.none()
        )
        now = timezone.now()
        upcoming_exams = [
            {
                "title": exam.title,
                "exam_date": exam.exam_date,
                "class_name": exam.class_group.name,
                "duration": exam.duration_minutes,
                "total_score": exam.total_score,
            }
            for exam in exams_qs.filter(exam_date__gte=now).order_by("exam_date")[:5]
        ]
        past_exams = [
            {
                "title": exam.title,
                "exam_date": exam.exam_date,
                "class_name": exam.class_group.name,
                "duration": exam.duration_minutes,
                "total_score": exam.total_score,
            }
            for exam in exams_qs.filter(exam_date__lt=now).order_by("-exam_date")[:5]
        ]

        outstanding_total = max(total_due - total_paid, Decimal("0"))
        progress_percent = (
            int(round((total_completed / total_sessions) * 100)) if total_sessions else 0
        )

        total_lessons = sum(len(lessons) for lessons in lessons_map.values()) or 1
        skill_definitions = [
            ("listening", _("Luyện nghe"), "fas fa-headphones-simple"),
            ("speaking", _("Luyện nói"), "fas fa-microphone"),
            ("reading", _("Luyện đọc"), "fas fa-book-open"),
            ("writing", _("Luyện viết"), "fas fa-pen-ruler"),
        ]
        skill_modules = []
        for key, title, icon in skill_definitions:
            count = skill_counts[key]
            portion = count / total_lessons if total_lessons else 0
            progress_value = (
                min(100, int(round(progress_percent * portion))) if progress_percent else int(portion * 100)
            )
            skill_modules.append(
                {
                    "key": key,
                    "title": title,
                    "icon": icon,
                    "count": count,
                    "progress": progress_value,
                }
            )

        flashcard_sets = [
            {
                "title": _("Từ vựng %(course)s") % {"course": course_info["course_title"]},
                "level": course_info["level_display"],
                "estimated_words": max(20, len(course_info["lessons"]) * 6),
            }
            for course_info in courses
        ]

        pronunciation_stats = {
            "attempts": total_completed,
            "accuracy": min(98, 65 + total_completed * 2) if total_completed else 65,
            "streak": min(14, len(upcoming_schedule) + 1),
        }

        learning_feed = []
        for session in upcoming_schedule:
            learning_feed.append(
                {
                    "type": "session",
                    "title": session.class_group.name,
                    "subtitle": session.date.strftime("%d/%m/%Y"),
                    "time": f"{session.start_time.strftime('%H:%M')} - {session.end_time.strftime('%H:%M')}",
                }
            )
        for exam in upcoming_exams:
            learning_feed.append(
                {
                    "type": "exam",
                    "title": exam["title"],
                    "subtitle": exam["class_name"],
                    "time": exam["exam_date"].strftime("%d/%m/%Y %H:%M"),
                }
            )

        schedule_timeline = defaultdict(list)
        for session in schedule_all:
            schedule_timeline[session.date].append(session)
        timeline = [
            {"date": date, "sessions": schedule_timeline[date]}
            for date in sorted(schedule_timeline.keys())
        ]

        self._student_bundle = {
            "courses": courses,
            "class_ids": class_ids_list,
            "upcoming_schedule": upcoming_schedule,
            "assignments": assignments,
            "upcoming_exams": upcoming_exams,
            "past_exams": past_exams,
            "flashcard_sets": flashcard_sets,
            "pronunciation_stats": pronunciation_stats,
            "progress_percent": progress_percent,
            "total_sessions": total_sessions,
            "completed_sessions": total_completed,
            "payments_summary": {
                "total_due": total_due,
                "total_paid": total_paid,
                "outstanding_total": outstanding_total,
            },
            "skill_modules": skill_modules,
            "monthly_progress": monthly_progress_list,
            "learning_feed": learning_feed[:8],
            "class_schedule": class_schedule,
            "schedule_timeline": timeline,
        }
        return self._student_bundle

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        student = self.get_student()
        nav_items = [
            {**item, "active": item["key"] == self.page_key} for item in self.get_nav_items()
        ]
        context.update(
            {
                "nav_items": nav_items,
                "page_key": self.page_key,
                "student": student,
            }
        )
        if student is None:
            context["missing_profile"] = True
            return context

        bundle = self._build_student_bundle(student)
        context.update(
            {
                "course_cards": bundle["courses"],
                "skill_modules": bundle["skill_modules"],
                "flashcard_sets": bundle["flashcard_sets"],
                "pronunciation_stats": bundle["pronunciation_stats"],
                "progress_percent": bundle["progress_percent"],
                "payments_summary": bundle["payments_summary"],
            }
        )
        context.update(self.get_page_context(bundle))
        return context


class StudentPortalDashboardView(StudentPortalBaseView):
    template_name = "dashboard/portal/student/dashboard.html"
    page_key = "dashboard"

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        dashboard_stats = {
            "overall_progress": bundle["progress_percent"],
            "sessions_completed": bundle["completed_sessions"],
            "sessions_total": bundle["total_sessions"],
            "assignments": len(bundle["assignments"]),
            "upcoming_exams": len(bundle["upcoming_exams"]),
            "outstanding_total": bundle["payments_summary"]["outstanding_total"],
        }
        return {
            "dashboard_stats": dashboard_stats,
            "upcoming_schedule": bundle["upcoming_schedule"],
            "assignments": bundle["assignments"][:4],
            "upcoming_exams": bundle["upcoming_exams"],
            "monthly_progress": bundle["monthly_progress"],
            "learning_feed": bundle["learning_feed"],
        }


class StudentPortalCoursesView(StudentPortalBaseView):
    template_name = "dashboard/portal/student/courses.html"
    page_key = "courses"

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {
            "courses": bundle["courses"],
            "flashcard_sets": bundle["flashcard_sets"],
        }


class StudentPortalClassesView(StudentPortalBaseView):
    template_name = "dashboard/portal/student/classes.html"
    page_key = "classes"

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {
            "schedule_timeline": bundle["schedule_timeline"],
            "class_schedule": bundle["class_schedule"],
        }


class StudentPortalExamsView(StudentPortalBaseView):
    template_name = "dashboard/portal/student/exams.html"
    page_key = "exams"

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {
            "upcoming_exams": bundle["upcoming_exams"],
            "past_exams": bundle["past_exams"],
        }


class StudentPortalProfileView(StudentPortalBaseView):
    template_name = "dashboard/portal/student/profile.html"
    page_key = "profile"

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {
            "learning_feed": bundle["learning_feed"],
            "skill_modules": bundle["skill_modules"],
            "payments_summary": bundle["payments_summary"],
        }


# ============================================================
# Teacher Portal
# ============================================================


class TeacherPortalBaseView(RoleRequiredMixin, TemplateView):
    role_group = "teacher"
    page_key: str = ""
    template_name: str = ""

    _teacher_bundle: dict[str, Any] | None = None

    def get_teacher(self) -> Teacher | None:
        user = self.request.user
        if not hasattr(user, "teacher"):
            return None
        try:
            return user.teacher
        except Teacher.DoesNotExist:
            return None

    def get_nav_items(self) -> list[dict[str, Any]]:
        return [
            {
                "key": "dashboard",
                "label": _("Trang tổng quan"),
                "icon": "fas fa-chalkboard-user",
                "url": reverse("teacher:home"),
            },
            {
                "key": "schedule",
                "label": _("Lịch giảng dạy"),
                "icon": "fas fa-calendar-days",
                "url": reverse("teacher:schedule"),
            },
            {
                "key": "classes",
                "label": _("Lớp phụ trách"),
                "icon": "fas fa-people-group",
                "url": reverse("teacher:classes"),
            },
            {
                "key": "resources",
                "label": _("Bài giảng & tài liệu"),
                "icon": "fas fa-folder-open",
                "url": reverse("teacher:resources"),
            },
            {
                "key": "profile",
                "label": _("Hồ sơ giảng viên"),
                "icon": "fas fa-user-gear",
                "url": reverse("teacher:profile"),
            },
        ]

    def _build_teacher_bundle(self, teacher: Teacher) -> dict[str, Any]:
        if self._teacher_bundle is not None:
            return self._teacher_bundle

        today = timezone.localdate()
        classes_qs = teacher.classes_teaching.select_related("course").order_by(
            "-start_date"
        )
        classes_data: list[dict[str, Any]] = []
        class_ids: list[int] = []
        lessons_map: dict[int, list[Lesson]] = {}
        total_students = 0
        active_classes = 0

        for class_group in classes_qs:
            class_ids.append(class_group.id)
            schedule_qs = class_group.schedules.order_by("date", "start_time")
            next_session = schedule_qs.filter(date__gte=today).first()
            student_count = (
                Student.objects.filter(payments__class_enrolled=class_group)
                .distinct()
                .count()
            )
            total_students += student_count
            if class_group.status == "ongoing":
                active_classes += 1
            lessons = list(class_group.lessons.order_by("order", "created_at"))
            lessons_map[class_group.id] = lessons
            classes_data.append(
                {
                    "class": class_group,
                    "course": class_group.course,
                    "status_display": class_group.get_status_display(),
                    "student_count": student_count,
                    "next_session": next_session,
                    "lessons": lessons,
                }
            )

        schedule_qs = (
            Schedule.objects.filter(class_group__teacher=teacher)
            .select_related("class_group")
            .order_by("date", "start_time")
        )
        upcoming_schedule = [
            session for session in schedule_qs if session.date >= today
        ][:6]
        schedule_timeline = defaultdict(list)
        for session in schedule_qs:
            schedule_timeline[session.date].append(session)
        timeline = [
            {"date": date, "sessions": schedule_timeline[date]}
            for date in sorted(schedule_timeline.keys())
        ]

        assignments = []
        if class_ids:
            for assignment in (
                Assignment.objects.filter(lesson__class_group_id__in=class_ids)
                .select_related("lesson", "lesson__class_group")
                .order_by("due_date")
            ):
                assignments.append(
                    {
                        "title": assignment.title,
                        "lesson_title": assignment.lesson.title,
                        "class_name": assignment.lesson.class_group.name,
                        "due_date": assignment.due_date,
                    }
                )

        exams = []
        if class_ids:
            for exam in (
                Exam.objects.filter(class_group_id__in=class_ids)
                .select_related("class_group")
                .order_by("exam_date")
            ):
                exams.append(
                    {
                        "title": exam.title,
                        "class_name": exam.class_group.name,
                        "exam_date": exam.exam_date,
                        "duration": exam.duration_minutes,
                    }
                )

        teacher_stats = {
            "total_classes": classes_qs.count(),
            "active_classes": active_classes,
            "upcoming_sessions": len(upcoming_schedule),
            "total_students": total_students,
        }

        salary_summary = {
            "base_salary": teacher.salary,
            "status": teacher.get_status_display(),
        }

        resource_feed = []
        for class_info in classes_data:
            for lesson in class_info["lessons"][:3]:
                resource_feed.append(
                    {
                        "class_name": class_info["class"].name,
                        "lesson_title": lesson.title,
                        "has_material": bool(lesson.materials),
                        "has_video": bool(lesson.video_url),
                    }
                )

        self._teacher_bundle = {
            "classes": classes_data,
            "assignments": assignments,
            "exams": exams,
            "upcoming_schedule": upcoming_schedule,
            "schedule_timeline": timeline,
            "teacher_stats": teacher_stats,
            "salary_summary": salary_summary,
            "lessons_map": lessons_map,
            "resource_feed": resource_feed[:8],
        }
        return self._teacher_bundle

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        teacher = self.get_teacher()
        nav_items = [
            {**item, "active": item["key"] == self.page_key} for item in self.get_nav_items()
        ]
        context.update(
            {
                "nav_items": nav_items,
                "page_key": self.page_key,
                "teacher": teacher,
            }
        )
        if teacher is None:
            context["missing_profile"] = True
            return context

        bundle = self._build_teacher_bundle(teacher)
        context.update(
            {
                "teacher_stats": bundle["teacher_stats"],
                "salary_summary": bundle["salary_summary"],
            }
        )
        context.update(self.get_page_context(bundle))
        return context


class TeacherPortalDashboardView(TeacherPortalBaseView):
    template_name = "dashboard/portal/teacher/dashboard.html"
    page_key = "dashboard"

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {
            "classes": bundle["classes"][:4],
            "upcoming_schedule": bundle["upcoming_schedule"],
            "assignments": bundle["assignments"][:5],
            "exams": bundle["exams"][:5],
        }


class TeacherPortalScheduleView(TeacherPortalBaseView):
    template_name = "dashboard/portal/teacher/schedule.html"
    page_key = "schedule"

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {
            "schedule_timeline": bundle["schedule_timeline"],
            "upcoming_schedule": bundle["upcoming_schedule"],
        }


class TeacherPortalClassesView(TeacherPortalBaseView):
    template_name = "dashboard/portal/teacher/classes.html"
    page_key = "classes"

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {"classes": bundle["classes"]}


class TeacherPortalResourcesView(TeacherPortalBaseView):
    template_name = "dashboard/portal/teacher/resources.html"
    page_key = "resources"

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {
            "classes": bundle["classes"],
            "resource_feed": bundle["resource_feed"],
        }


class TeacherPortalProfileView(TeacherPortalBaseView):
    template_name = "dashboard/portal/teacher/profile.html"
    page_key = "profile"

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {
            "teacher_stats": bundle["teacher_stats"],
            "salary_summary": bundle["salary_summary"],
            "resource_feed": bundle["resource_feed"][:5],
        }


# ============================================================
# Finance Portal
# ============================================================


class FinancePortalBaseView(RoleRequiredMixin, TemplateView):
    role_group = "finance"
    page_key: str = ""
    template_name: str = ""

    _finance_bundle: dict[str, Any] | None = None

    def get_finance_manager(self) -> FinancialManager | None:
        user = self.request.user
        if not hasattr(user, "financialmanager"):
            return None
        try:
            return user.financialmanager
        except FinancialManager.DoesNotExist:
            return None

    def get_nav_items(self) -> list[dict[str, Any]]:
        return [
            {
                "key": "dashboard",
                "label": _("Tổng quan tài chính"),
                "icon": "fas fa-chart-line",
                "url": reverse("finance:home"),
            },
            {
                "key": "payments",
                "label": _("Quản lý thanh toán"),
                "icon": "fas fa-receipt",
                "url": reverse("finance:payments"),
            },
            {
                "key": "invoices",
                "label": _("Hóa đơn & công nợ"),
                "icon": "fas fa-file-invoice-dollar",
                "url": reverse("finance:invoices"),
            },
            {
                "key": "reports",
                "label": _("Báo cáo"),
                "icon": "fas fa-file-chart-column",
                "url": reverse("finance:reports"),
            },
        ]

    def _build_finance_bundle(self, manager: FinancialManager) -> dict[str, Any]:
        if self._finance_bundle is not None:
            return self._finance_bundle

        now = timezone.now()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        payments_qs = Payment.objects.select_related(
            "student", "course", "class_enrolled"
        ).order_by("-created_at")
        payments_recent = list(payments_qs[:8])

        revenue_month = (
            payments_qs.filter(
                approved_at__gte=month_start, status__in=["paid", "partial"]
            ).aggregate(total=Sum("amount_paid"))["total"]
            or Decimal("0")
        )
        outstanding_total = (
            payments_qs.filter(status__in=["pending", "partial"]).aggregate(
                total=Sum("total_amount")
            )["total"]
            or Decimal("0")
        )
        payments_summary = (
            payments_qs.values("status")
            .annotate(total_amount=Sum("total_amount"), total_paid=Sum("amount_paid"), count=Count("id"))
            .order_by()
        )

        course_revenue = (
            payments_qs.filter(status__in=["paid", "partial"])
            .values("course__title")
            .annotate(total=Sum("amount_paid"))
            .order_by("-total")[:5]
        )

        finance_records_qs = FinancialRecord.objects.order_by("-record_date")
        revenue_total = (
            finance_records_qs.filter(category="revenue").aggregate(total=Sum("amount"))[
                "total"
            ]
            or Decimal("0")
        )
        expense_total = (
            finance_records_qs.filter(category="expense").aggregate(total=Sum("amount"))[
                "total"
            ]
            or Decimal("0")
        )
        record_breakdown = list(
            finance_records_qs.values("category", "subcategory")
            .annotate(total=Sum("amount"))
            .order_by("category", "subcategory")
        )

        reports_recent = list(
            FinancialReport.objects.order_by("-start_date", "-created_at")[:6]
        )

        outstanding_payments = list(
            payments_qs.filter(status__in=["pending", "partial"])[:12]
        )

        self._finance_bundle = {
            "payments_recent": payments_recent,
            "payments_summary": payments_summary,
            "course_revenue": course_revenue,
            "revenue_month": revenue_month,
            "outstanding_total": outstanding_total,
            "revenue_total": revenue_total,
            "expense_total": expense_total,
            "net_income": revenue_total - expense_total,
            "record_breakdown": record_breakdown,
            "reports_recent": reports_recent,
            "outstanding_payments": outstanding_payments,
        }
        return self._finance_bundle

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        manager = self.get_finance_manager()
        nav_items = [
            {**item, "active": item["key"] == self.page_key} for item in self.get_nav_items()
        ]
        context.update(
            {
                "nav_items": nav_items,
                "page_key": self.page_key,
                "finance_manager": manager,
            }
        )
        if manager is None:
            context["missing_profile"] = True
            return context

        bundle = self._build_finance_bundle(manager)
        context.update(self.get_page_context(bundle))
        return context


class FinancePortalDashboardView(FinancePortalBaseView):
    template_name = "dashboard/portal/finance/dashboard.html"
    page_key = "dashboard"

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {
            "revenue_month": bundle["revenue_month"],
            "net_income": bundle["net_income"],
            "outstanding_total": bundle["outstanding_total"],
            "payments_summary": bundle["payments_summary"],
            "course_revenue": bundle["course_revenue"],
            "payments_recent": bundle["payments_recent"],
        }


class FinancePortalPaymentsView(FinancePortalBaseView):
    template_name = "dashboard/portal/finance/payments.html"
    page_key = "payments"

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {
            "payments_recent": bundle["payments_recent"],
            "payments_summary": bundle["payments_summary"],
        }


class FinancePortalInvoicesView(FinancePortalBaseView):
    template_name = "dashboard/portal/finance/invoices.html"
    page_key = "invoices"

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {
            "outstanding_payments": bundle["outstanding_payments"],
            "outstanding_total": bundle["outstanding_total"],
        }


class FinancePortalReportsView(FinancePortalBaseView):
    template_name = "dashboard/portal/finance/reports.html"
    page_key = "reports"

    def get_page_context(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return {
            "reports_recent": bundle["reports_recent"],
            "record_breakdown": bundle["record_breakdown"],
            "revenue_total": bundle["revenue_total"],
            "expense_total": bundle["expense_total"],
            "net_income": bundle["net_income"],
        }


# ============================================================
# Auth (HTMX login/logout) and post-login router
# ============================================================


@method_decorator(never_cache, name="dispatch")
class LoginHTMXView(View):
    """
    GET thường -> trang full (có CSS/JS)
    GET ?partial=1 hoặc HTMX -> partial form
    POST -> nếu hợp lệ: redirect theo vai trò hoặc ?next=
    """

    template_full = "account/login_htmx.html"
    template_partial = "account/_login_form.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        if request.user.is_authenticated:
            target = _safe_next_url(request) or _target_by_role(request)
            if _is_htmx(request):
                resp = HttpResponse("")
                resp["HX-Redirect"] = target
                return resp
            return redirect(target)

        if _is_htmx(request) or request.GET.get("partial") == "1":
            return render(
                request, self.template_partial, {"form": AuthenticationForm(request)}
            )

        return render(request, self.template_full, {})

    def post(self, request: HttpRequest) -> HttpResponse:
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())

            # Ghi nhớ đăng nhập
            if request.POST.get("remember"):
                request.session.set_expiry(60 * 60 * 24 * 30)  # 30 ngày
            else:
                request.session.set_expiry(0)  # hết phiên

            target = _safe_next_url(request) or _target_by_role(request)
            if _is_htmx(request):
                resp = HttpResponse("")
                resp["HX-Redirect"] = target
                return resp
            return redirect(target)

        if _is_htmx(request):
            return render(request, self.template_partial, {"form": form}, status=400)
        return render(request, self.template_full, {"form": form}, status=400)


class LogoutView(View):
    def post(self, request: HttpRequest) -> HttpResponse:
        logout(request)
        target = resolve_url(
            getattr(settings, "ACCOUNT_LOGOUT_REDIRECT_URL", "/accounts/login/")
        )
        if _is_htmx(request):
            resp = HttpResponse("")
            resp["HX-Redirect"] = target
            return resp
        return redirect(target)


@login_required
def post_login_router(request: HttpRequest) -> HttpResponse:
    """
    Đặt LOGIN_REDIRECT_URL = /post-login/ để luôn đi qua đây sau đăng nhập.
    Sẽ tôn trọng ?next=..., nếu không có thì điều hướng theo vai trò.
    """
    target = _safe_next_url(request) or _target_by_role(request)
    return redirect(target)
