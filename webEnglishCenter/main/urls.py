from django.urls import include, path
from django.views.generic import TemplateView

from . import views

# Public site
public_patterns = [
    path("", views.home, name="home"),
]

# Dashboard: students
students_patterns = [
    path("", views.StudentListView.as_view(), name="list"),
    path("add/", views.StudentCreateView.as_view(), name="create"),
    path("<int:pk>/edit/", views.StudentUpdateView.as_view(), name="update"),
    path("<int:pk>/delete/", views.StudentDeleteView.as_view(), name="delete"),
    path("import/", views.StudentImportView.as_view(), name="import"),
    path("export/", views.StudentExportView.as_view(), name="export"),
]

# Dashboard: teachers
teachers_patterns = [
    path("", views.TeacherListView.as_view(), name="list"),
    path("add/", views.TeacherCreateView.as_view(), name="create"),
    path("<int:pk>/edit/", views.TeacherUpdateView.as_view(), name="update"),
    path("<int:pk>/delete/", views.TeacherDeleteView.as_view(), name="delete"),
]

dashboard_patterns = [
    path("students/", include((students_patterns, "students"), namespace="students")),
    path("teachers/", include((teachers_patterns, "teachers"), namespace="teachers")),
]

# Placeholder portals (yet to be implemented)
placeholder_view = TemplateView.as_view(template_name="placeholders/coming_soon.html")

student_portal_patterns = [
    path("dashboard/", placeholder_view, name="home"),
    path("courses/", placeholder_view, name="courses"),
    path("classes/", placeholder_view, name="classes"),
    path("exams/", placeholder_view, name="exams"),
    path("profile/", placeholder_view, name="profile"),
]

teacher_portal_patterns = [
    path("dashboard/", placeholder_view, name="home"),
    path("schedule/", placeholder_view, name="schedule"),
    path("classes/", placeholder_view, name="classes"),
    path("salary/", placeholder_view, name="salary"),
    path("profile/", placeholder_view, name="profile"),
]

finance_portal_patterns = [
    path("dashboard/", placeholder_view, name="home"),
    path("payments/", placeholder_view, name="payments"),
    path("invoices/", placeholder_view, name="invoices"),
    path("reports/", placeholder_view, name="reports"),
]

urlpatterns = [
    path("", include((public_patterns, "public"), namespace="public")),
    path(
        "dashboard/", include((dashboard_patterns, "dashboard"), namespace="dashboard")
    ),
    path(
        "student/", include((student_portal_patterns, "student"), namespace="student")
    ),
    path(
        "teacher/", include((teacher_portal_patterns, "teacher"), namespace="teacher")
    ),
    path(
        "finance/", include((finance_portal_patterns, "finance"), namespace="finance")
    ),
]
