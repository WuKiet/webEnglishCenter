from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Protocol, cast, runtime_checkable

import phonenumbers
from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from phonenumbers import NumberParseException, PhoneNumberFormat

from .models import FinancialManager, Student, Teacher


@runtime_checkable
class _ModelFormLike(Protocol):
    cleaned_data: dict[str, Any]
    data: Any
    instance: Any
    _meta: Any
    fields: dict[str, forms.Field]

    def add_prefix(self, field_name: str) -> str: ...


class PhoneNormalizationMixin:
    """Common phone cleaning logic using libphonenumber."""

    phone_region: str = "VN"
    phone_field_name: str = "phone"

    error_invalid_phone = _("Enter a valid Vietnamese phone number (10 digits).")
    error_duplicate_phone = _("Phone number already exists.")

    def _clean_phone(self, field_name: str | None = None) -> str | None:
        self_like = cast(_ModelFormLike, self)
        target_field = field_name or self.phone_field_name
        value = self_like.cleaned_data.get(target_field)
        if not value:
            return None

        raw_value = str(value)
        try:
            parsed = phonenumbers.parse(raw_value, self.phone_region)
        except NumberParseException as exc:  # pragma: no cover
            raise ValidationError(self.error_invalid_phone) from exc

        if not phonenumbers.is_valid_number_for_region(parsed, self.phone_region):
            raise ValidationError(self.error_invalid_phone)

        e164 = phonenumbers.format_number(parsed, PhoneNumberFormat.E164)
        normalized: str = "0" + e164[3:] if e164.startswith("+84") else e164

        if not normalized.isdigit() or len(normalized) != 10:
            raise ValidationError(self.error_invalid_phone)

        qs = self_like._meta.model._default_manager.filter(**{target_field: normalized})
        if getattr(self_like.instance, "pk", None):
            qs = qs.exclude(pk=self_like.instance.pk)
        if qs.exists():
            raise ValidationError(self.error_duplicate_phone)
        return normalized


class FlatpickrDateMixin:
    """Ensure incoming dates match dd/mm/yyyy as emitted by Flatpickr."""

    date_input_format = "%d/%m/%Y"
    flatpickr_display_format = "dd/mm/yyyy"
    flatpickr_attr = {
        "class": "form-control flatpickr",
        "data-date-format": "d/m/Y",
        "placeholder": "dd/mm/yyyy",
        "autocomplete": "off",
    }

    def _configure_flatpickr_field(self, field_name: str) -> None:
        self_like = cast(_ModelFormLike, self)
        if field_name not in self_like.fields:
            return
        self_like.fields[field_name].widget = forms.DateInput(
            format=self.date_input_format,
            attrs=self.flatpickr_attr.copy(),
        )
        self_like.fields[field_name].input_formats = [self.date_input_format]

    def _date_format_error(self) -> ValidationError:
        return ValidationError(
            _("Date must match format %(fmt)s."),
            params={"fmt": self.flatpickr_display_format},
        )

    def _clean_flatpickr_date(self, field_name: str) -> date | None:
        self_like = cast(_ModelFormLike, self)
        value: Any = self_like.cleaned_data.get(field_name)
        if value in (None, ""):
            return None

        if isinstance(value, date):
            raw_value = self_like.data.get(self_like.add_prefix(field_name))
            if (
                raw_value
                and raw_value.strip()
                and raw_value.strip() != value.strftime(self.date_input_format)
            ):
                raise self._date_format_error()
            return value

        raw_value = str(value).strip()
        if not raw_value:
            return None
        try:
            return datetime.strptime(raw_value, self.date_input_format).date()
        except ValueError as exc:
            raise self._date_format_error() from exc


class BasePersonForm(PhoneNormalizationMixin, FlatpickrDateMixin, forms.ModelForm):
    """ModelForm base for people entities."""

    email_field_name: str = "email"
    error_duplicate_email = _("Email already exists.")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                css_class = "form-check-input"
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                css_class = "form-select"
            else:
                css_class = "form-control"
            existing = widget.attrs.get("class", "")
            widget.attrs["class"] = f"{existing} {css_class}".strip()

    def clean_phone(self) -> str | None:
        return self._clean_phone(self.phone_field_name)

    def clean_email(self) -> str | None:
        field_name = self.email_field_name
        value = self.cleaned_data.get(field_name)
        if not value:
            return None
        normalized = str(value).strip().lower()
        qs = self._meta.model._default_manager.filter(**{field_name: normalized})
        if getattr(self.instance, "pk", None):
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError(self.error_duplicate_email)
        return normalized


class StudentForm(BasePersonForm):
    class Meta:
        model = Student
        fields = [
            "full_name",
            "gender",
            "birth_date",
            "address",
            "email",
            "phone",
            "level",
            "status",
            "current_class",
            "notes",
        ]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._configure_flatpickr_field("birth_date")

    def clean_birth_date(self) -> date | None:
        return self._clean_flatpickr_date("birth_date")


class TeacherForm(BasePersonForm):
    class Meta:
        model = Teacher
        fields = [
            "full_name",
            "gender",
            "birth_date",
            "email",
            "phone",
            "bio",
            "avatar",
            "specialization",
            "start_date",
            "address",
            "salary",
            "status",
        ]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._configure_flatpickr_field("birth_date")
        self._configure_flatpickr_field("start_date")
        salary_field = self.fields["salary"]
        salary_field.widget.attrs.update(
            {
                "class": f"{salary_field.widget.attrs.get('class', '')} form-control currency-input".strip(),
                "inputmode": "decimal",
                "data-currency-mask": "vi-VN",
                "placeholder": "0",
            }
        )

    def clean_birth_date(self) -> date | None:
        return self._clean_flatpickr_date("birth_date")

    def clean_start_date(self) -> date | None:
        return self._clean_flatpickr_date("start_date")

    def clean_salary(self) -> Decimal:
        value = self.cleaned_data.get("salary")
        if value in (None, ""):
            return Decimal("0")
        if isinstance(value, Decimal):
            return value
        raw = str(value)
        normalized = (
            raw.replace("\u20ab", "")
            .replace("VND", "")
            .replace(",", "")
            .replace(".", "")
            .replace(" ", "")
            .strip()
        )
        if not normalized:
            return Decimal("0")
        try:
            return Decimal(normalized)
        except InvalidOperation as exc:
            raise ValidationError(_("Enter a valid amount.")) from exc


class FinancialManagerForm(BasePersonForm):
    class Meta:
        model = FinancialManager
        fields = [
            "full_name",
            "gender",
            "birth_date",
            "email",
            "phone",
            "bio",
            "avatar",
            "permission_level",
            "department",
            "salary",
            "status",
            "start_date",
            "address",
        ]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._configure_flatpickr_field("birth_date")
        self._configure_flatpickr_field("start_date")

    def clean_birth_date(self) -> date | None:
        return self._clean_flatpickr_date("birth_date")

    def clean_start_date(self) -> date | None:
        return self._clean_flatpickr_date("start_date")


class StudentImportForm(forms.Form):
    file = forms.FileField(
        label=_("Data file (CSV or XLSX)"),
        help_text=_(
            "Supported formats: CSV, XLSX. The first row must contain headers."
        ),
    )

    def clean_file(self):
        uploaded = self.cleaned_data["file"]
        suffix = Path(uploaded.name).suffix.lower()
        if suffix not in {".csv", ".xlsx", ".xls"}:
            raise ValidationError(
                _("Unsupported file type. Please upload CSV or XLSX.")
            )
        uploaded.seek(0)
        return uploaded
