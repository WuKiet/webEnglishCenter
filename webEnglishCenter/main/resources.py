from import_export import fields, resources
from import_export.widgets import DateWidget

from .models import Student


class StudentResource(resources.ModelResource):
    birth_date = fields.Field(
        column_name="birth_date",
        attribute="birth_date",
        widget=DateWidget(format="%d/%m/%Y"),
    )
    created_at = fields.Field(
        column_name="created_at",
        attribute="created_at",
        widget=DateWidget(format="%d/%m/%Y %H:%M"),
    )

    class Meta:
        model = Student
        fields = (
            "id",
            "full_name",
            "gender",
            "birth_date",
            "email",
            "phone",
            "level",
            "status",
            "address",
            "created_at",
        )
        export_order = (
            "id",
            "full_name",
            "gender",
            "birth_date",
            "email",
            "phone",
            "level",
            "status",
            "address",
            "created_at",
        )
        clean_model_instances = True
        skip_unchanged = True
        report_skipped = True
