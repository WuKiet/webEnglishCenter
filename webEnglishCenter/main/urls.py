from django.urls import include, path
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

# Admin dashboard
admin_patterns = [
    path("", views.AdminDashboardView.as_view(), name="home"),
    path("section/<slug:section>/", views.AdminDashboardView.as_view(), name="section"),
    # Students
    path(
        "students/htmx/list/",
        views.AdminStudentListView.as_view(),
        name="student-list",
    ),
    path(
        "students/htmx/create/",
        views.AdminStudentCreateView.as_view(),
        name="student-create",
    ),
    path(
        "students/htmx/<int:pk>/edit/",
        views.AdminStudentUpdateView.as_view(),
        name="student-update",
    ),
    path(
        "students/htmx/<int:pk>/delete/",
        views.AdminStudentDeleteView.as_view(),
        name="student-delete",
    ),
    # Teachers
    path(
        "teachers/htmx/list/",
        views.AdminTeacherListView.as_view(),
        name="teacher-list",
    ),
    path(
        "teachers/htmx/create/",
        views.AdminTeacherCreateView.as_view(),
        name="teacher-create",
    ),
    path(
        "teachers/htmx/<int:pk>/edit/",
        views.AdminTeacherUpdateView.as_view(),
        name="teacher-update",
    ),
    path(
        "teachers/htmx/<int:pk>/delete/",
        views.AdminTeacherDeleteView.as_view(),
        name="teacher-delete",
    ),
    # Finance staff
    path(
        "finance-staff/htmx/list/",
        views.AdminFinanceStaffListView.as_view(),
        name="finance-staff-list",
    ),
    path(
        "finance-staff/htmx/create/",
        views.AdminFinanceStaffCreateView.as_view(),
        name="finance-staff-create",
    ),
    path(
        "finance-staff/htmx/<int:pk>/edit/",
        views.AdminFinanceStaffUpdateView.as_view(),
        name="finance-staff-update",
    ),
    path(
        "finance-staff/htmx/<int:pk>/delete/",
        views.AdminFinanceStaffDeleteView.as_view(),
        name="finance-staff-delete",
    ),
    # Courses
    path(
        "courses/htmx/list/",
        views.AdminCourseListView.as_view(),
        name="course-list",
    ),
    path(
        "courses/htmx/create/",
        views.AdminCourseCreateView.as_view(),
        name="course-create",
    ),
    path(
        "courses/htmx/<int:pk>/edit/",
        views.AdminCourseUpdateView.as_view(),
        name="course-update",
    ),
    path(
        "courses/htmx/<int:pk>/delete/",
        views.AdminCourseDeleteView.as_view(),
        name="course-delete",
    ),
    # Classes
    path(
        "classes/htmx/list/",
        views.AdminClassListView.as_view(),
        name="class-list",
    ),
    path(
        "classes/htmx/create/",
        views.AdminClassCreateView.as_view(),
        name="class-create",
    ),
    path(
        "classes/htmx/<int:pk>/edit/",
        views.AdminClassUpdateView.as_view(),
        name="class-update",
    ),
    path(
        "classes/htmx/<int:pk>/delete/",
        views.AdminClassDeleteView.as_view(),
        name="class-delete",
    ),
]

dashboard_patterns = [
    path("students/", include((students_patterns, "students"), namespace="students")),
    path("teachers/", include((teachers_patterns, "teachers"), namespace="teachers")),
]

student_portal_patterns = [
    path("dashboard/", views.StudentPortalDashboardView.as_view(), name="home"),
    path("courses/", views.StudentPortalCoursesView.as_view(), name="courses"),
    path("classes/", views.StudentPortalClassesView.as_view(), name="classes"),
    path("exams/", views.StudentPortalExamsView.as_view(), name="exams"),
    path("profile/", views.StudentPortalProfileView.as_view(), name="profile"),
]

teacher_portal_patterns = [
    path("dashboard/", views.TeacherPortalDashboardView.as_view(), name="home"),
    path("schedule/", views.TeacherPortalScheduleView.as_view(), name="schedule"),
    path("classes/", views.TeacherPortalClassesView.as_view(), name="classes"),
    path("resources/", views.TeacherPortalResourcesView.as_view(), name="resources"),
    path("profile/", views.TeacherPortalProfileView.as_view(), name="profile"),
]

finance_portal_patterns = [
    path("dashboard/", views.FinancePortalDashboardView.as_view(), name="home"),
    path("payments/", views.FinancePortalPaymentsView.as_view(), name="payments"),
    path("invoices/", views.FinancePortalInvoicesView.as_view(), name="invoices"),
    path("reports/", views.FinancePortalReportsView.as_view(), name="reports"),
]

urlpatterns = [
    path("", include((public_patterns, "public"), namespace="public")),
    path(
        "dashboard/admin/",
        include((admin_patterns, "adminpanel"), namespace="adminpanel"),
    ),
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
