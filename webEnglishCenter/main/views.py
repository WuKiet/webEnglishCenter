# main/views.py
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, cast
from urllib.parse import quote_plus, unquote_plus

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import (
    Http404,
    HttpRequest,
    HttpResponse,
)
from django.shortcuts import redirect, render, resolve_url
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.generic import CreateView, DeleteView, FormView, ListView, UpdateView
from tablib import Dataset

from .filters import StudentFilter, TeacherFilter
from .forms import StudentForm, StudentImportForm, TeacherForm
from .models import Student, Teacher
from .resources import StudentResource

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


def _target_by_role(request: HttpRequest) -> str:
    """Resolve post-login redirect target based on user roles."""
    user = request.user
    try:
        if user.is_superuser or user.is_staff:
            return cast(str, reverse("students:list"))
        if user.groups.filter(name__iexact="finance").exists():
            return cast(str, reverse("finance:home"))
        if user.groups.filter(name__iexact="teacher").exists():
            return cast(str, reverse("teacher:home"))
        if user.groups.filter(name__iexact="student").exists():
            return cast(str, reverse("student:home"))
    except Exception:
        pass
    return cast(str, resolve_url(getattr(settings, "LOGIN_REDIRECT_URL", "/")))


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
        resp = super().form_valid(form)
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
        resp = super().form_valid(form)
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
                with transaction.atomic():
                    form.save()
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
        resp = super().form_valid(form)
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
        resp = super().form_valid(form)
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
        resp = super().delete(request, *args, **kwargs)
        messages.success(request, _("Teacher deleted successfully."))
        return resp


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
