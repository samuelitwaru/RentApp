from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from core.models import Property, Unit

DEFAULT_CATEGORIES = [
    ("Repairs & Maintenance", ""),
    ("Utilities", ""),
    ("Property Tax/Rates", ""),
    ("Security", ""),
    ("Cleaning", ""),
    ("Insurance", ""),
    ("Agent/Commission", ""),
    ("Legal", ""),
    ("Other", ""),
]


class ExpenseCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "expense categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Project(models.Model):
    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Expense(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="expenses")
    unit = models.ForeignKey(
        Unit, on_delete=models.SET_NULL, null=True, blank=True, related_name="expenses"
    )
    category = models.ForeignKey(
        ExpenseCategory, on_delete=models.PROTECT, related_name="expenses"
    )
    project = models.ForeignKey(
        Project, on_delete=models.PROTECT, null=True, blank=True, related_name="expenses"
    )
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=1,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    unit_price = models.DecimalField(
        max_digits=12, decimal_places=0, validators=[MinValueValidator(1)]
    )
    # Stored total (quantity x unit price, rounded to whole UGX) so reports can sum it.
    amount = models.DecimalField(
        max_digits=12, decimal_places=0, validators=[MinValueValidator(1)]
    )
    date = models.DateField()
    description = models.CharField(max_length=255)
    vendor = models.CharField(max_length=255, blank=True, verbose_name="Vendor/payee")
    attachment = models.FileField(upload_to="expenses/", blank=True, null=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="expenses"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]

    def __str__(self):
        return f"{self.description} - {self.amount}"

    @staticmethod
    def compute_amount(quantity, unit_price):
        return (Decimal(quantity) * Decimal(unit_price)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)

    def quantity_display(self):
        """Quantity without trailing zeros, e.g. 2 or 2.5."""
        return format(self.quantity.normalize(), "f") if self.quantity is not None else ""

    def clean(self):
        super().clean()
        if self.quantity is not None and self.unit_price is not None:
            self.amount = self.compute_amount(self.quantity, self.unit_price)
            if self.amount < 1:
                raise ValidationError("The total (quantity × unit price) must be at least UGX 1.")

    def save(self, *args, **kwargs):
        if self.unit_price is None and self.amount is not None:
            # Created with only a total (e.g. older code paths): treat it as 1 × amount.
            self.quantity = self.quantity or 1
            self.unit_price = self.amount
        if self.quantity is not None and self.unit_price is not None:
            self.amount = self.compute_amount(self.quantity, self.unit_price)
        super().save(*args, **kwargs)


class ProjectIncome(models.Model):
    project = models.ForeignKey(Project, on_delete=models.PROTECT, related_name="incomes")
    amount = models.DecimalField(
        max_digits=12, decimal_places=0, validators=[MinValueValidator(1)]
    )
    date = models.DateField()
    description = models.CharField(max_length=255)
    payer = models.CharField(max_length=255, blank=True, verbose_name="Received from")
    reference = models.CharField(max_length=100, blank=True, verbose_name="Reference/transaction ID")
    attachment = models.FileField(upload_to="project_incomes/", blank=True, null=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="project_incomes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]
        verbose_name = "project income"

    def __str__(self):
        return f"{self.project}: {self.description} - {self.amount}"
