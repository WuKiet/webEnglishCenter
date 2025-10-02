from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import Course, Student, Teacher


@admin.register(Student)
class StudentAdmin(SimpleHistoryAdmin):
    list_display = ("full_name", "email", "phone", "status", "created_at")
    search_fields = ("full_name", "email", "phone")
    list_filter = ("status",)


@admin.register(Teacher)
class TeacherAdmin(SimpleHistoryAdmin):
    list_display = ("full_name", "email", "phone", "status")
    search_fields = ("full_name", "email", "phone", "expertise")
    list_filter = ("status",)


@admin.register(Course)
class CourseAdmin(SimpleHistoryAdmin):
    list_display = ("code", "title", "status", "tuition_fee")
    search_fields = ("code", "title")
    list_filter = ("status",)
    filter_horizontal = ("teachers",)
