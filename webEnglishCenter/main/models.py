"""Domain models for core entities."""

from __future__ import annotations

from auditlog.registry import auditlog
from django.db import models
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords


class TimeStampedModel(models.Model):
    """Abstract base model with created/updated timestamps."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Student(TimeStampedModel):
    """Represents a student enrolled at the center."""

    class Status(models.TextChoices):
        ACTIVE = "active", _("Đang hoạt động")
        INACTIVE = "inactive", _("Ngừng hoạt động")
        SUSPENDED = "suspended", _("Tạm hoãn")

    full_name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, unique=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    history = HistoricalRecords()

    class Meta:
        ordering = ["full_name"]
        verbose_name = "Student"
        verbose_name_plural = "Students"

    def __str__(self) -> str:
        return str(self.full_name)


class Teacher(TimeStampedModel):
    """Tracks teaching staff."""

    class Status(models.TextChoices):
        ACTIVE = "active", _("Đang hoạt động")
        INACTIVE = "inactive", _("Ngừng hoạt động")
        ON_LEAVE = "on_leave", _("Đang nghỉ phép")

    full_name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, unique=True)
    expertise = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    history = HistoricalRecords()

    class Meta:
        ordering = ["full_name"]
        verbose_name = "Teacher"
        verbose_name_plural = "Teachers"

    def __str__(self) -> str:
        return str(self.full_name)


class Course(TimeStampedModel):
    """Course offered by the center."""

    class Status(models.TextChoices):
        PLANNED = "planned", _("Chuẩn bị khai giảng")
        ENROLLING = "enrolling", _("Đang tuyển sinh")
        RUNNING = "running", _("Đang diễn ra")
        COMPLETED = "completed", _("Đã hoàn thành")
        CANCELLED = "cancelled", _("Đã hủy")

    title = models.CharField(max_length=255)
    code = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PLANNED,
    )
    tuition_fee = models.PositiveIntegerField(help_text="Số tiền tính bằng VND")
    teachers = models.ManyToManyField(Teacher, related_name="courses", blank=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["title"]
        verbose_name = "Course"
        verbose_name_plural = "Courses"

    def __str__(self) -> str:
        return f"{self.code} - {self.title}"


# Register models with django-auditlog for automatic change auditing

auditlog.register(Student)
auditlog.register(Teacher)
auditlog.register(Course)
