from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinLengthValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone


class BaseModel(models.Model):
    """Model cơ sở để kế thừa các trường chung"""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


# Học viên
class Student(BaseModel):
    # Liên kết với User (nếu dùng hệ thống login Django)
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)

    # Thông tin cá nhân
    full_name = models.CharField(max_length=100)  # Tăng max_length
    first_name = models.CharField(max_length=50, blank=True)
    last_name = models.CharField(max_length=50, blank=True)
    gender = models.CharField(
        max_length=10,
        choices=[("Nam", "Nam"), ("Nữ", "Nữ"), ("Khác", "Khác")],
        default="Khác",
    )  # Thêm option Khác
    birth_date = models.DateField(null=True, blank=True)
    address = models.TextField(null=True, blank=True)

    # Liên hệ
    email = models.EmailField(max_length=100, unique=True)
    phone = models.CharField(
        max_length=10,
        validators=[MinLengthValidator(10)],
        unique=True,
        help_text="Số điện thoại 10 chữ số",
    )

    # Thông tin đăng ký khóa học
    courses = models.ManyToManyField(
        "Course", through="Payment", related_name="students"
    )

    # Trình độ học tập
    LEVEL_CHOICES = [
        ("Beginner", "Beginner"),
        ("Intermediate", "Intermediate"),
        ("Advanced", "Advanced"),
    ]
    level = models.CharField(max_length=50, choices=LEVEL_CHOICES, default="Beginner")

    # Trạng thái học tập
    STATUS_CHOICES = [
        ("Active", "Đang học"),
        ("Completed", "Hoàn thành"),
        ("Dropped", "Bỏ học"),
        ("Pending", "Chờ xếp lớp"),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Pending")

    # Lớp học hiện tại
    current_class = models.ForeignKey(
        "Class",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="current_students",
        verbose_name="Lớp học hiện tại",
    )

    # Ghi chú
    notes = models.TextField(blank=True, null=True, help_text="Ghi chú về học viên")

    class Meta:
        verbose_name = "Học viên"
        verbose_name_plural = "Học viên"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.full_name} ({self.email})"

    def save(self, *args, **kwargs):
        if self.full_name:
            names = self.full_name.strip().split()
            if names:
                self.first_name = names[-1]
                self.last_name = " ".join(names[:-1]) if len(names) > 1 else ""

        # Validate email và phone
        if self.email:
            self.email = self.email.lower()

        super().save(*args, **kwargs)

    @property
    def total_payments(self):
        """Tổng số tiền đã thanh toán"""
        return self.payments.aggregate(total=Sum("amount_paid"))["total"] or 0


# Giảng viên
class Teacher(BaseModel):
    # Quan hệ
    user = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True)

    # Thông tin cá nhân
    full_name = models.CharField(max_length=100)
    first_name = models.CharField(max_length=50, blank=True)
    last_name = models.CharField(max_length=50, blank=True)
    gender = models.CharField(
        max_length=10,
        choices=[("Nam", "Nam"), ("Nữ", "Nữ"), ("Khác", "Khác")],
        default="Khác",
    )
    birth_date = models.DateField(null=True, blank=True)

    # Liên hệ
    email = models.EmailField(max_length=100, unique=True)
    phone = models.CharField(max_length=10, unique=True)

    # Thông tin chuyên môn
    bio = models.TextField(blank=True, null=True)
    avatar = models.ImageField(upload_to="teachers/avatars/", null=True, blank=True)
    specialization = models.CharField(
        max_length=200, blank=True, verbose_name="Chuyên môn"
    )
    start_date = models.DateField(null=True, blank=True)
    # Khác
    address = models.TextField(blank=True, null=True)
    salary = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )

    # Quản lý
    STATUS_CHOICES = [
        ("Active", "Đang làm"),
        ("Inactive", "Nghỉ làm"),
        ("OnLeave", "Nghỉ phép"),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Active")

    class Meta:
        verbose_name = "Giáo viên"
        verbose_name_plural = "Giáo viên"

    def __str__(self):
        return f"{self.full_name} ({self.email})"

    def save(self, *args, **kwargs):
        if self.full_name:
            names = self.full_name.strip().split()
            if names:
                self.first_name = names[-1]
                self.last_name = " ".join(names[:-1]) if len(names) > 1 else ""

        if self.email:
            self.email = self.email.lower()

        super().save(*args, **kwargs)

    @property
    def active_classes(self):
        """Lấy danh sách lớp đang dạy"""
        return self.teachers_classes.filter(status="ongoing")


# Người quản lý tài chính
class FinancialManager(BaseModel):
    # Quan hệ
    user = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True)

    # Thông tin cá nhân
    full_name = models.CharField(max_length=100)
    first_name = models.CharField(max_length=50, blank=True)
    last_name = models.CharField(max_length=50, blank=True)
    gender = models.CharField(
        max_length=10,
        choices=[("Nam", "Nam"), ("Nữ", "Nữ"), ("Khác", "Khác")],
        default="Khác",
    )
    birth_date = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True, null=True)
    # Liên hệ
    email = models.EmailField(max_length=100, unique=True)
    phone = models.CharField(max_length=10, unique=True)

    # Thông tin chuyên môn
    bio = models.TextField(blank=True, null=True)
    avatar = models.ImageField(
        upload_to="financial_managers/avatars/", null=True, blank=True
    )

    # Phân quyền và quản lý
    PERMISSION_LEVEL_CHOICES = [
        ("junior", "Nhân viên tài chính"),
        ("senior", "Quản lý tài chính"),
        ("director", "Giám đốc tài chính"),
    ]
    permission_level = models.CharField(
        max_length=20, choices=PERMISSION_LEVEL_CHOICES, default="junior"
    )

    # Thông tin công việc
    department = models.CharField(
        max_length=100, default="Tài chính", verbose_name="Phòng ban"
    )
    salary = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )

    # Quản lý
    STATUS_CHOICES = [
        ("Active", "Đang làm"),
        ("Inactive", "Nghỉ làm"),
        ("OnLeave", "Nghỉ phép"),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Active")

    # Thời gian bắt đầu làm việc
    start_date = models.DateField(
        default=timezone.now, verbose_name="Ngày bắt đầu làm việc"
    )

    # Giới hạn phê duyệt
    approval_limit = models.DecimalField(
        max_digits=12,
        decimal_places=0,
        default=10000000,
        validators=[MinValueValidator(0)],
        verbose_name="Hạn mức phê duyệt (VNĐ)",
    )

    class Meta:
        verbose_name = "Quản lý tài chính"
        verbose_name_plural = "Quản lý tài chính"
        ordering = ["-start_date"]

    def __str__(self):
        return (
            f"{self.full_name} ({self.email}) - {self.get_permission_level_display()}"
        )

    def save(self, *args, **kwargs):
        if self.full_name:
            names = self.full_name.strip().split()
            if names:
                self.first_name = names[-1]
                self.last_name = " ".join(names[:-1]) if len(names) > 1 else ""

        if self.email:
            self.email = self.email.lower()

        # Tự động thiết lập hạn mức phê duyệt dựa trên cấp bậc
        if self.permission_level == "junior":
            self.approval_limit = 10000000  # 10 triệu
        elif self.permission_level == "senior":
            self.approval_limit = 50000000  # 50 triệu
        elif self.permission_level == "director":
            self.approval_limit = 1000000000  # 1 tỷ

        super().save(*args, **kwargs)

    @property
    def can_approve_large_transactions(self):
        """Kiểm tra có thể phê duyệt giao dịch lớn không"""
        return self.permission_level in ["senior", "director"]

    @property
    def total_approved_amount(self):
        """Tổng số tiền đã phê duyệt trong tháng"""
        start_of_month = timezone.now().replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )
        return (
            self.approved_transactions.filter(
                created_at__gte=start_of_month, status="approved"
            ).aggregate(total=Sum("amount"))["total"]
            or 0
        )


# Khóa học
class Course(BaseModel):
    LEVEL_CHOICES = [
        ("Beginner", "Beginner"),
        ("Intermediate", "Intermediate"),
        ("Advanced", "Advanced"),
        ("AllLevels", "Mọi trình độ"),
    ]

    # Thông tin cơ bản
    title = models.CharField(max_length=200, verbose_name="Tên khóa học")
    description = models.TextField(verbose_name="Mô tả")
    level = models.CharField(max_length=50, choices=LEVEL_CHOICES, default="Beginner")
    price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name="Học phí",
    )
    is_active = models.BooleanField(default=True, verbose_name="Đang hoạt động")

    class Meta:
        verbose_name = "Khóa học"
        verbose_name_plural = "Khóa học"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def student_count(self):
        """Số học viên đã đăng ký"""
        return self.students.count()


# Lớp học
class Class(BaseModel):
    STATUS_CHOICES = [
        ("upcoming", "Sắp khai giảng"),
        ("ongoing", "Đang học"),
        ("finished", "Đã kết thúc"),
        ("cancelled", "Đã hủy"),
    ]

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="classes")
    teacher = models.ForeignKey(
        Teacher, on_delete=models.SET_NULL, null=True, related_name="classes_teaching"
    )
    name = models.CharField(max_length=200, verbose_name="Tên lớp")
    start_date = models.DateField(verbose_name="Ngày bắt đầu")
    end_date = models.DateField(verbose_name="Ngày kết thúc")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="upcoming")

    # Lịch học
    DAYS_OF_WEEK = [
        (0, "Thứ 2"),
        (1, "Thứ 3"),
        (2, "Thứ 4"),
        (3, "Thứ 5"),
        (4, "Thứ 6"),
        (5, "Thứ 7"),
        (6, "Chủ nhật"),
    ]
    days_of_week = models.JSONField(default=list, verbose_name="Ngày học trong tuần")
    start_time = models.TimeField(verbose_name="Giờ bắt đầu")
    end_time = models.TimeField(verbose_name="Giờ kết thúc")

    # Địa điểm
    room = models.CharField(
        max_length=100, null=True, blank=True, verbose_name="Phòng học"
    )
    location = models.TextField(blank=True, null=True, verbose_name="Địa điểm")

    # Thông tin khác
    max_students = models.PositiveIntegerField(
        default=20, verbose_name="Số học viên tối đa"
    )
    notes = models.TextField(blank=True, null=True, verbose_name="Ghi chú")

    class Meta:
        verbose_name = "Lớp học"
        verbose_name_plural = "Lớp học"
        ordering = ["-start_date"]

    def __str__(self):
        return f"{self.course.title} - {self.name}"

    def clean(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError("Ngày bắt đầu phải trước ngày kết thúc.")

        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValidationError("Giờ bắt đầu phải trước giờ kết thúc.")

    def update_status(self):
        """Tự động cập nhật trạng thái theo ngày hiện tại"""
        today = timezone.localdate()

        if self.status == "cancelled":
            return  # Không cập nhật nếu đã hủy

        if today < self.start_date:
            self.status = "upcoming"
        elif self.start_date <= today <= self.end_date:
            self.status = "ongoing"
        else:
            self.status = "finished"

    def save(self, *args, **kwargs):
        self.full_clean()
        self.update_status()
        super().save(*args, **kwargs)

    @property
    def student_count(self):
        """Số học viên trong lớp"""
        return self.enrolled_students.count()

    @property
    def duration_days(self):
        """Tính số ngày học"""
        if self.start_date and self.end_date:
            return (self.end_date - self.start_date).days
        return 0

    def is_full(self):
        """Kiểm tra lớp đã đầy chưa"""
        return self.student_count >= self.max_students


# Lịch học
class Schedule(BaseModel):
    class_group = models.ForeignKey(
        Class, on_delete=models.CASCADE, related_name="schedules"
    )
    date = models.DateField(verbose_name="Ngày học")
    start_time = models.TimeField(verbose_name="Giờ bắt đầu")
    end_time = models.TimeField(verbose_name="Giờ kết thúc")
    room = models.CharField(max_length=100, verbose_name="Phòng học")

    STATUS_CHOICES = [
        ("scheduled", "Đã lên lịch"),
        ("completed", "Đã hoàn thành"),
        ("cancelled", "Đã hủy"),
    ]
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="scheduled"
    )

    # Ghi chú buổi học
    notes = models.TextField(blank=True, null=True, verbose_name="Ghi chú buổi học")
    topics = models.TextField(blank=True, null=True, verbose_name="Nội dung buổi học")

    class Meta:
        verbose_name = "Lịch học"
        verbose_name_plural = "Lịch học"
        unique_together = ("date", "room", "start_time", "end_time")
        ordering = ["date", "start_time"]

    def __str__(self):
        return (
            f"{self.class_group.name} - {self.date} ({self.start_time}-{self.end_time})"
        )

    def clean(self):
        if self.start_time >= self.end_time:
            raise ValidationError("Giờ bắt đầu phải trước giờ kết thúc.")

        # Kiểm tra trùng lịch phòng học
        conflicts = Schedule.objects.filter(
            room=self.room, date=self.date, status__in=["scheduled", "completed"]
        ).exclude(pk=self.pk)

        for conflict in conflicts:
            if not (
                self.end_time <= conflict.start_time
                or self.start_time >= conflict.end_time
            ):
                raise ValidationError(
                    f"Phòng {self.room} đã có lịch học khác từ {conflict.start_time} đến {conflict.end_time}"
                )


# Thanh toán
class Payment(BaseModel):
    STATUS_CHOICES = [
        ("pending", "Chưa thanh toán"),
        ("partial", "Thanh toán một phần"),
        ("paid", "Đã thanh toán"),
        ("cancelled", "Đã hủy"),
        ("refunded", "Đã hoàn tiền"),
    ]

    student = models.ForeignKey(
        Student, on_delete=models.CASCADE, related_name="payments"
    )
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="payments"
    )
    class_enrolled = models.ForeignKey(
        Class, on_delete=models.SET_NULL, null=True, blank=True, related_name="payments"
    )

    # Thông tin thanh toán
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name="Tổng số tiền",
    )
    amount_paid = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name="Số tiền đã thanh toán",
    )
    payment_date = models.DateField(
        null=True, blank=True, verbose_name="Ngày thanh toán"
    )
    due_date = models.DateField(null=True, blank=True, verbose_name="Hạn thanh toán")

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    # Phương thức thanh toán
    PAYMENT_METHODS = [
        ("cash", "Tiền mặt"),
        ("bank_transfer", "Chuyển khoản"),
        ("card", "Thẻ"),
        ("other", "Khác"),
    ]
    payment_method = models.CharField(
        max_length=20, choices=PAYMENT_METHODS, default="cash"
    )

    # Phê duyệt của quản lý tài chính
    financial_manager = models.ForeignKey(
        FinancialManager,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_payments",
        verbose_name="Người phê duyệt",
    )
    approved_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Thời gian phê duyệt"
    )

    # Ghi chú
    notes = models.TextField(blank=True, null=True, verbose_name="Ghi chú")

    class Meta:
        verbose_name = "Thanh toán"
        verbose_name_plural = "Thanh toán"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.student.full_name} - {self.course.title} - {self.get_status_display()}"

    def clean(self):
        if self.amount_paid > self.total_amount:
            raise ValidationError(
                "Số tiền đã thanh toán không thể lớn hơn tổng số tiền"
            )

    def update_status(self):
        """Cập nhật trạng thái thanh toán"""
        if self.amount_paid >= self.total_amount:
            self.status = "paid"
        elif self.amount_paid > 0:
            self.status = "partial"
        else:
            self.status = "pending"

    def save(self, *args, **kwargs):
        self.update_status()
        if self.status == "paid" and not self.payment_date:
            self.payment_date = timezone.now().date()
        super().save(*args, **kwargs)

    @property
    def remaining_amount(self):
        """Số tiền còn lại cần thanh toán"""
        return max(self.total_amount - self.amount_paid, 0)

    @property
    def payment_percentage(self):
        """Phần trăm đã thanh toán"""
        if self.total_amount > 0:
            return (self.amount_paid / self.total_amount) * 100
        return 0

    def approve(self, financial_manager):
        """Phê duyệt thanh toán bởi quản lý tài chính"""
        if self.total_amount > financial_manager.approval_limit:
            raise ValidationError(
                f"Quản lý chỉ có thể phê duyệt thanh toán dưới {financial_manager.approval_limit:,.0f} VNĐ"
            )

        self.financial_manager = financial_manager
        self.approved_at = timezone.now()
        self.save()


# Giao dịch thu ngân
class CashierTransaction(BaseModel):
    PAYMENT_METHODS = [
        ("cash", "Tiền mặt"),
        ("bank_transfer", "Chuyển khoản"),
        ("card", "Thẻ"),
        ("installment", "Trả góp"),
    ]

    payment = models.ForeignKey(
        Payment, on_delete=models.CASCADE, related_name="transactions"
    )
    cashier = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, verbose_name="Thu ngân"
    )

    # Thông tin giao dịch
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        verbose_name="Số tiền",
    )
    method = models.CharField(
        max_length=20, choices=PAYMENT_METHODS, verbose_name="Phương thức"
    )
    transaction_date = models.DateTimeField(
        default=timezone.now, verbose_name="Ngày giao dịch"
    )
    reference_number = models.CharField(
        max_length=100, blank=True, null=True, verbose_name="Số tham chiếu"
    )

    # Phê duyệt của quản lý tài chính (cho giao dịch lớn)
    financial_manager = models.ForeignKey(
        FinancialManager,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_transactions",
        verbose_name="Người phê duyệt",
    )
    approved_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Thời gian phê duyệt"
    )

    # Trạng thái giao dịch
    STATUS_CHOICES = [
        ("pending", "Chờ xử lý"),
        ("completed", "Hoàn thành"),
        ("cancelled", "Đã hủy"),
        ("requires_approval", "Cần phê duyệt"),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    notes = models.TextField(blank=True, null=True, verbose_name="Ghi chú")

    class Meta:
        verbose_name = "Giao dịch thu ngân"
        verbose_name_plural = "Giao dịch thu ngân"
        ordering = ["-transaction_date"]

    def __str__(self):
        return f"{self.payment.student.full_name} - {self.amount:,.0f} VNĐ"

    def clean(self):
        if self.amount <= 0:
            raise ValidationError("Số tiền giao dịch phải lớn hơn 0")

        # Kiểm tra nếu giao dịch lớn cần phê duyệt
        if self.amount > 5000000:  # 5 triệu
            self.status = "requires_approval"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Cập nhật tổng số tiền đã thanh toán
        total_paid = (
            self.payment.transactions.filter(status="completed").aggregate(
                total=Sum("amount")
            )["total"]
            or 0
        )
        self.payment.amount_paid = total_paid
        self.payment.save()

    def approve(self, financial_manager):
        """Phê duyệt giao dịch bởi quản lý tài chính"""
        if self.amount > financial_manager.approval_limit:
            raise ValidationError(
                f"Quản lý chỉ có thể phê duyệt giao dịch dưới {financial_manager.approval_limit:,.0f} VNĐ"
            )

        self.financial_manager = financial_manager
        self.approved_at = timezone.now()
        self.status = "completed"
        self.save()


# Chi phí và thu nhập
class FinancialRecord(BaseModel):
    CATEGORY_CHOICES = [
        ("revenue", "Thu nhập"),
        ("expense", "Chi phí"),
    ]

    REVENUE_SUBCATEGORIES = [
        ("tuition", "Học phí"),
        ("book_sales", "Bán sách"),
        ("other_income", "Thu nhập khác"),
    ]

    EXPENSE_SUBCATEGORIES = [
        ("salary", "Lương giáo viên"),
        ("rent", "Thuê mặt bằng"),
        ("utilities", "Tiện ích"),
        ("equipment", "Thiết bị"),
        ("marketing", "Marketing"),
        ("other_expense", "Chi phí khác"),
    ]

    # Thông tin cơ bản
    category = models.CharField(
        max_length=20, choices=CATEGORY_CHOICES, verbose_name="Loại"
    )
    subcategory = models.CharField(max_length=20, verbose_name="Danh mục con")
    description = models.TextField(verbose_name="Mô tả")
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        verbose_name="Số tiền",
    )

    # Thông tin thời gian
    record_date = models.DateField(default=timezone.now, verbose_name="Ngày ghi nhận")

    # Người tạo và phê duyệt
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_financial_records",
        verbose_name="Người tạo",
    )
    financial_manager = models.ForeignKey(
        FinancialManager,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_financial_records",
        verbose_name="Người phê duyệt",
    )
    approved_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Thời gian phê duyệt"
    )

    # Trạng thái
    STATUS_CHOICES = [
        ("draft", "Nháp"),
        ("submitted", "Đã gửi"),
        ("approved", "Đã phê duyệt"),
        ("rejected", "Đã từ chối"),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")

    # Tài liệu đính kèm
    document = models.FileField(
        upload_to="financial_records/", null=True, blank=True, verbose_name="Tài liệu"
    )
    notes = models.TextField(blank=True, null=True, verbose_name="Ghi chú")

    class Meta:
        verbose_name = "Bản ghi tài chính"
        verbose_name_plural = "Bản ghi tài chính"
        ordering = ["-record_date"]

    def __str__(self):
        return f"{self.get_category_display()} - {self.description} - {self.amount:,.0f} VNĐ"

    def clean(self):
        # Tự động chọn subcategory dựa trên category
        if self.category == "revenue" and self.subcategory not in [
            sc[0] for sc in self.REVENUE_SUBCATEGORIES
        ]:
            self.subcategory = "other_income"
        elif self.category == "expense" and self.subcategory not in [
            sc[0] for sc in self.EXPENSE_SUBCATEGORIES
        ]:
            self.subcategory = "other_expense"

    def get_subcategory_display(self):
        """Hiển thị tên danh mục con"""
        if self.category == "revenue":
            for sc in self.REVENUE_SUBCATEGORIES:
                if sc[0] == self.subcategory:
                    return sc[1]
        else:
            for sc in self.EXPENSE_SUBCATEGORIES:
                if sc[0] == self.subcategory:
                    return sc[1]
        return self.subcategory

    def approve(self, financial_manager):
        """Phê duyệt bản ghi tài chính"""
        if self.amount > financial_manager.approval_limit:
            raise ValidationError(
                f"Quản lý chỉ có thể phê duyệt bản ghi dưới {financial_manager.approval_limit:,.0f} VNĐ"
            )

        self.financial_manager = financial_manager
        self.approved_at = timezone.now()
        self.status = "approved"
        self.save()


# Báo cáo tài chính
class FinancialReport(BaseModel):
    REPORT_TYPES = [
        ("daily", "Báo cáo ngày"),
        ("weekly", "Báo cáo tuần"),
        ("monthly", "Báo cáo tháng"),
        ("yearly", "Báo cáo năm"),
        ("custom", "Báo cáo tùy chỉnh"),
    ]

    # Thông tin báo cáo
    title = models.CharField(max_length=200, verbose_name="Tiêu đề báo cáo")
    report_type = models.CharField(
        max_length=20, choices=REPORT_TYPES, verbose_name="Loại báo cáo"
    )
    start_date = models.DateField(verbose_name="Từ ngày")
    end_date = models.DateField(verbose_name="Đến ngày")

    # Dữ liệu báo cáo (lưu dưới dạng JSON)
    report_data = models.JSONField(default=dict, verbose_name="Dữ liệu báo cáo")

    # Tổng quan tài chính
    total_revenue = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name="Tổng thu"
    )
    total_expenses = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, verbose_name="Tổng chi"
    )

    # Người tạo và phê duyệt
    created_by = models.ForeignKey(
        FinancialManager,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_reports",
        verbose_name="Người tạo",
    )
    approved_by = models.ForeignKey(
        FinancialManager,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_reports",
        verbose_name="Người phê duyệt",
    )
    approved_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Thời gian phê duyệt"
    )

    # Trạng thái
    STATUS_CHOICES = [
        ("draft", "Nháp"),
        ("generated", "Đã tạo"),
        ("approved", "Đã phê duyệt"),
        ("published", "Đã xuất bản"),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")

    # File báo cáo
    report_file = models.FileField(
        upload_to="financial_reports/",
        null=True,
        blank=True,
        verbose_name="File báo cáo",
    )
    notes = models.TextField(blank=True, null=True, verbose_name="Ghi chú")

    class Meta:
        verbose_name = "Báo cáo tài chính"
        verbose_name_plural = "Báo cáo tài chính"
        ordering = ["-start_date"]

    def __str__(self):
        return f"{self.title} - {self.start_date} đến {self.end_date}"

    @property
    def net_income(self):
        """Lợi nhuận ròng"""
        return self.total_revenue - self.total_expenses

    @property
    def profit_margin(self):
        """Tỷ suất lợi nhuận"""
        if self.total_revenue > 0:
            return (self.net_income / self.total_revenue) * 100
        return 0

    def generate_report(self):
        """Tạo dữ liệu báo cáo"""
        # Logic để tổng hợp dữ liệu tài chính trong khoảng thời gian
        records = FinancialRecord.objects.filter(
            record_date__range=[self.start_date, self.end_date], status="approved"
        )

        self.total_revenue = (
            records.filter(category="revenue").aggregate(total=Sum("amount"))["total"]
            or 0
        )
        self.total_expenses = (
            records.filter(category="expense").aggregate(total=Sum("amount"))["total"]
            or 0
        )

        # Lưu chi tiết theo danh mục
        self.report_data = {
            "revenue_by_category": {},
            "expenses_by_category": {},
            "transactions_count": records.count(),
            # Thêm các thống kê khác
        }

        self.status = "generated"
        self.save()


# Điểm danh
class Attendance(BaseModel):
    student = models.ForeignKey(
        Student, on_delete=models.CASCADE, related_name="attendances"
    )
    schedule = models.ForeignKey(
        Schedule, on_delete=models.CASCADE, related_name="attendances"
    )
    class_group = models.ForeignKey(
        Class, on_delete=models.CASCADE, related_name="attendances"
    )

    STATUS_CHOICES = [
        ("present", "Có mặt"),
        ("absent", "Vắng"),
        ("late", "Đi muộn"),
        ("excused", "Nghỉ có phép"),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="present")

    # Thời gian điểm danh
    check_in = models.DateTimeField(null=True, blank=True, verbose_name="Giờ vào")
    check_out = models.DateTimeField(null=True, blank=True, verbose_name="Giờ ra")

    notes = models.TextField(blank=True, null=True, verbose_name="Ghi chú")

    class Meta:
        verbose_name = "Điểm danh"
        verbose_name_plural = "Điểm danh"
        unique_together = ("student", "schedule")
        ordering = ["-schedule__date", "student__full_name"]

    def __str__(self):
        return f"{self.student.full_name} - {self.schedule.date} - {self.get_status_display()}"

    def clean(self):
        if self.check_in and self.check_out and self.check_in > self.check_out:
            raise ValidationError("Giờ vào không thể sau giờ ra")


# Các model còn lại giữ nguyên với cải tiến nhỏ
class Lesson(BaseModel):
    class_group = models.ForeignKey(
        Class, on_delete=models.CASCADE, related_name="lessons"
    )
    title = models.CharField(max_length=200, verbose_name="Tiêu đề")
    content = models.TextField(verbose_name="Nội dung")
    order = models.PositiveIntegerField(default=0, verbose_name="Thứ tự bài học")

    # Tài liệu
    materials = models.FileField(
        upload_to="lessons/materials/", null=True, blank=True, verbose_name="Tài liệu"
    )
    video_url = models.URLField(null=True, blank=True, verbose_name="Video URL")

    class Meta:
        verbose_name = "Bài học"
        verbose_name_plural = "Bài học"
        ordering = ["order", "created_at"]

    def __str__(self):
        return f"{self.class_group.name} - {self.title}"


class Assignment(BaseModel):
    lesson = models.ForeignKey(
        Lesson, on_delete=models.CASCADE, related_name="assignments"
    )
    title = models.CharField(max_length=200, verbose_name="Tiêu đề")
    description = models.TextField(verbose_name="Mô tả")
    due_date = models.DateTimeField(verbose_name="Hạn nộp")
    max_score = models.PositiveIntegerField(default=100, verbose_name="Điểm tối đa")

    class Meta:
        verbose_name = "Bài tập"
        verbose_name_plural = "Bài tập"
        ordering = ["due_date"]

    def __str__(self):
        return f"{self.lesson.title} - {self.title}"


class Exam(BaseModel):
    class_group = models.ForeignKey(
        Class, on_delete=models.CASCADE, related_name="exams"
    )
    title = models.CharField(max_length=200, verbose_name="Tiêu đề")
    exam_date = models.DateTimeField(verbose_name="Ngày thi")
    duration_minutes = models.PositiveIntegerField(
        default=60, verbose_name="Thời lượng (phút)"
    )
    total_score = models.PositiveIntegerField(default=100, verbose_name="Tổng điểm")
    description = models.TextField(blank=True, null=True, verbose_name="Mô tả")

    class Meta:
        verbose_name = "Bài kiểm tra"
        verbose_name_plural = "Bài kiểm tra"
        ordering = ["exam_date"]

    def __str__(self):
        return f"{self.class_group.name} - {self.title}"


class Feedback(BaseModel):
    student = models.ForeignKey(
        Student, on_delete=models.CASCADE, related_name="feedbacks"
    )
    course = models.ForeignKey(
        Course, on_delete=models.SET_NULL, null=True, related_name="feedbacks"
    )
    class_group = models.ForeignKey(
        Class,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="feedbacks",
    )

    RATING_CHOICES = [
        (1, "1 sao - Rất tệ"),
        (2, "2 sao - Tệ"),
        (3, "3 sao - Bình thường"),
        (4, "4 sao - Tốt"),
        (5, "5 sao - Rất tốt"),
    ]
    rating = models.PositiveSmallIntegerField(
        choices=RATING_CHOICES, verbose_name="Đánh giá"
    )
    comment = models.TextField(verbose_name="Nhận xét")
    is_approved = models.BooleanField(default=False, verbose_name="Đã duyệt")

    class Meta:
        verbose_name = "Đánh giá"
        verbose_name_plural = "Đánh giá"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.student.full_name} - {self.course.title} - {self.rating} sao"
