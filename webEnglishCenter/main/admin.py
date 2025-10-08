from django.contrib import admin

from .models import (
    Assignment,
    Attendance,
    CashierTransaction,
    Class,
    Course,
    Exam,
    Feedback,
    FinancialManager,
    FinancialRecord,
    FinancialReport,
    Lesson,
    Payment,
    Schedule,
    Student,
    Teacher,
)


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = (
        "full_name",
        "email",
        "phone",
        "level",
        "status",
        "current_class",
        "created_at",
    )
    search_fields = ("full_name", "email", "phone")
    list_filter = ("level", "status", "gender")
    autocomplete_fields = ("current_class",)
    readonly_fields = ("created_at", "updated_at")
    list_select_related = ("current_class",)


@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = (
        "full_name",
        "email",
        "phone",
        "specialization",
        "status",
        "start_date",
    )
    search_fields = ("full_name", "email", "phone", "specialization")
    list_filter = ("status", "gender")
    readonly_fields = ("created_at", "updated_at")


@admin.register(FinancialManager)
class FinancialManagerAdmin(admin.ModelAdmin):
    list_display = (
        "full_name",
        "email",
        "phone",
        "permission_level",
        "status",
        "approval_limit",
    )
    search_fields = ("full_name", "email", "phone")
    list_filter = ("permission_level", "status")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "level",
        "price",
        "is_active",
        "student_total",
        "created_at",
    )
    search_fields = ("title",)
    list_filter = ("level", "is_active")
    readonly_fields = ("created_at", "updated_at")

    @admin.display(description="Students")
    def student_total(self, obj):
        return obj.student_count


@admin.register(Class)
class ClassAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "course",
        "teacher",
        "status",
        "start_date",
        "end_date",
        "max_students",
    )
    search_fields = ("name", "course__title", "teacher__full_name")
    list_filter = ("status", "course", "teacher")
    autocomplete_fields = ("course", "teacher")
    readonly_fields = ("created_at", "updated_at")
    date_hierarchy = "start_date"


@admin.register(Schedule)
class ScheduleAdmin(admin.ModelAdmin):
    list_display = ("class_group", "date", "start_time", "end_time", "room", "status")
    search_fields = ("class_group__name", "room")
    list_filter = ("status", "class_group")
    autocomplete_fields = ("class_group",)
    readonly_fields = ("created_at", "updated_at")
    date_hierarchy = "date"


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "course",
        "class_enrolled",
        "total_amount",
        "amount_paid",
        "payment_method",
        "status",
        "payment_date",
        "due_date",
    )
    search_fields = ("student__full_name", "student__email", "course__title")
    list_filter = ("status", "payment_method", "course")
    autocomplete_fields = ("student", "course", "class_enrolled", "financial_manager")
    readonly_fields = ("approved_at", "created_at", "updated_at")


@admin.register(CashierTransaction)
class CashierTransactionAdmin(admin.ModelAdmin):
    list_display = (
        "payment",
        "amount",
        "method",
        "status",
        "transaction_date",
        "cashier",
        "financial_manager",
    )
    search_fields = ("payment__student__full_name", "reference_number")
    list_filter = ("status", "method")
    autocomplete_fields = ("payment", "cashier", "financial_manager")
    readonly_fields = ("created_at", "updated_at", "approved_at")
    date_hierarchy = "transaction_date"


@admin.register(FinancialRecord)
class FinancialRecordAdmin(admin.ModelAdmin):
    list_display = (
        "description",
        "category",
        "get_subcategory_display",
        "amount",
        "status",
        "record_date",
    )
    search_fields = ("description", "created_by__username")
    list_filter = ("category", "status", "record_date")
    autocomplete_fields = ("created_by", "financial_manager")
    readonly_fields = ("created_at", "updated_at", "approved_at")
    date_hierarchy = "record_date"


@admin.register(FinancialReport)
class FinancialReportAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "report_type",
        "status",
        "start_date",
        "end_date",
        "total_revenue",
        "total_expenses",
    )
    search_fields = ("title",)
    list_filter = ("report_type", "status")
    autocomplete_fields = ("created_by", "approved_by")
    readonly_fields = ("approved_at", "created_at", "updated_at")
    date_hierarchy = "start_date"


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "class_group",
        "schedule",
        "status",
        "check_in",
        "check_out",
    )
    search_fields = ("student__full_name", "class_group__name")
    list_filter = ("status", "class_group")
    autocomplete_fields = ("student", "class_group", "schedule")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("title", "class_group", "order", "created_at")
    search_fields = ("title", "class_group__name")
    list_filter = ("class_group",)
    autocomplete_fields = ("class_group",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ("title", "lesson", "due_date", "max_score")
    search_fields = ("title", "lesson__title")
    list_filter = ("lesson",)
    autocomplete_fields = ("lesson",)
    readonly_fields = ("created_at", "updated_at")
    date_hierarchy = "due_date"


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "class_group",
        "exam_date",
        "duration_minutes",
        "total_score",
    )
    search_fields = ("title", "class_group__name")
    list_filter = ("class_group",)
    autocomplete_fields = ("class_group",)
    readonly_fields = ("created_at", "updated_at")
    date_hierarchy = "exam_date"


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "course",
        "class_group",
        "rating",
        "is_approved",
        "created_at",
    )
    search_fields = ("student__full_name", "course__title")
    list_filter = ("rating", "is_approved")
    autocomplete_fields = ("student", "course", "class_group")
    readonly_fields = ("created_at", "updated_at")
