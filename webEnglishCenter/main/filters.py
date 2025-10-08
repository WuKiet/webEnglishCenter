from datetime import datetime

import django_filters
from django import forms
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from .models import Student, Teacher

DATE_FORMAT = "%d/%m/%Y"
PLACEHOLDER_DATE = "dd/mm/yyyy"


class BaseDateFilterSet(django_filters.FilterSet):
    created_from = django_filters.CharFilter(
        label=_("From date"), method="filter_created_from"
    )
    created_to = django_filters.CharFilter(
        label=_("To date"), method="filter_created_to"
    )

    date_format = DATE_FORMAT

    def _configure_date_widget(self, field_name: str) -> None:
        if field_name not in self.form.fields:
            return
        self.form.fields[field_name].widget = forms.DateInput(
            format=self.date_format,
            attrs={
                "class": "form-control flatpickr",
                "data-date-format": "d/m/Y",
                "placeholder": PLACEHOLDER_DATE,
                "autocomplete": "off",
            },
        )

    def _parse_date(self, value: str):
        value = (value or "").strip()
        if not value:
            return None
        try:
            return datetime.strptime(value, self.date_format)
        except ValueError:
            self.form.add_error(
                None,
                _("Date must follow the format %(fmt)s.") % {"fmt": PLACEHOLDER_DATE},
            )
            return None

    def filter_created_from(self, queryset, name, value):
        parsed = self._parse_date(value)
        if not parsed:
            return queryset
        return queryset.filter(created_at__date__gte=parsed.date())

    def filter_created_to(self, queryset, name, value):
        parsed = self._parse_date(value)
        if not parsed:
            return queryset
        return queryset.filter(created_at__date__lte=parsed.date())


class StudentFilter(BaseDateFilterSet):
    search = django_filters.CharFilter(label=_("Keyword"), method="filter_search")
    level = django_filters.ChoiceFilter(
        label=_("Level"),
        choices=Student.LEVEL_CHOICES,
        empty_label=_("-- All levels --"),
    )
    status = django_filters.ChoiceFilter(
        label=_("Status"),
        choices=Student.STATUS_CHOICES,
        empty_label=_("-- All statuses --"),
    )

    class Meta:
        model = Student
        fields = ["search", "level", "status", "created_from", "created_to"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        search_widget = self.form.fields["search"].widget
        search_widget.attrs.setdefault("class", "form-control")
        search_widget.attrs.setdefault(
            "placeholder", _("Full name, email, phone number")
        )

        for field_name in ("level", "status"):
            widget = self.form.fields[field_name].widget
            widget.attrs.setdefault("class", "form-select")

        self._configure_date_widget("created_from")
        self._configure_date_widget("created_to")

    def filter_search(self, queryset, name, value):
        value = (value or "").strip()
        if not value:
            return queryset
        return queryset.filter(
            Q(full_name__icontains=value)
            | Q(email__icontains=value)
            | Q(phone__icontains=value)
        )


class TeacherFilter(BaseDateFilterSet):
    search = django_filters.CharFilter(label=_("Keyword"), method="filter_search")
    status = django_filters.ChoiceFilter(
        label=_("Status"),
        choices=Teacher.STATUS_CHOICES,
        empty_label=_("-- All statuses --"),
    )

    class Meta:
        model = Teacher
        fields = ["search", "status", "created_from", "created_to"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        search_widget = self.form.fields["search"].widget
        search_widget.attrs.setdefault("class", "form-control")
        search_widget.attrs.setdefault(
            "placeholder", _("Full name, email, phone number")
        )
        self.form.fields["status"].widget.attrs.setdefault("class", "form-select")
        self._configure_date_widget("created_from")
        self._configure_date_widget("created_to")

    def filter_search(self, queryset, name, value):
        value = (value or "").strip()
        if not value:
            return queryset
        return queryset.filter(
            Q(full_name__icontains=value)
            | Q(email__icontains=value)
            | Q(phone__icontains=value)
            | Q(specialization__icontains=value)
        )
