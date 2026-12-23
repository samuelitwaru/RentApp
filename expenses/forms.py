from django import forms
from django.utils import timezone

from core.forms import BOOTSTRAP_SELECT, BOOTSTRAP_TEXT
from .models import Expense, ExpenseCategory, Project, ProjectIncome


class DateDefaultsToTodayMixin:
    """On a new, unsubmitted form, pre-fill the date field with today's date."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk and not self.is_bound and not self.initial.get("date"):
            self.initial["date"] = timezone.localdate()


class ExpenseCategoryForm(forms.ModelForm):
    class Meta:
        model = ExpenseCategory
        fields = ["name", "description"]
        widgets = {
            "name": forms.TextInput(attrs=BOOTSTRAP_TEXT),
            "description": forms.Textarea(attrs={**BOOTSTRAP_TEXT, "rows": 2}),
        }


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ["name", "description"]
        widgets = {
            "name": forms.TextInput(attrs=BOOTSTRAP_TEXT),
            "description": forms.Textarea(attrs={**BOOTSTRAP_TEXT, "rows": 3}),
        }


class ExpenseForm(DateDefaultsToTodayMixin, forms.ModelForm):
    class Meta:
        model = Expense
        fields = ["property", "unit", "category", "project", "quantity", "unit_price", "date", "description", "vendor", "attachment"]
        labels = {"unit_price": "Unit price (UGX)", "date": "Expense date"}
        widgets = {
            "property": forms.Select(attrs=BOOTSTRAP_SELECT),
            "unit": forms.Select(attrs=BOOTSTRAP_SELECT),
            "category": forms.Select(attrs=BOOTSTRAP_SELECT),
            "project": forms.Select(attrs=BOOTSTRAP_SELECT),
            "quantity": forms.NumberInput(attrs={**BOOTSTRAP_TEXT, "step": "0.01", "min": "0.01"}),
            "unit_price": forms.NumberInput(attrs={**BOOTSTRAP_TEXT, "step": "1", "min": "1"}),
            "date": forms.DateInput(attrs={**BOOTSTRAP_TEXT, "type": "date"}),
            "description": forms.TextInput(attrs=BOOTSTRAP_TEXT),
            "vendor": forms.TextInput(attrs=BOOTSTRAP_TEXT),
        }


class ProjectIncomeForm(DateDefaultsToTodayMixin, forms.ModelForm):
    class Meta:
        model = ProjectIncome
        fields = ["project", "amount", "date", "description", "payer", "reference", "attachment"]
        labels = {"amount": "Amount (UGX)", "date": "Income date"}
        widgets = {
            "project": forms.Select(attrs=BOOTSTRAP_SELECT),
            "amount": forms.NumberInput(attrs={**BOOTSTRAP_TEXT, "step": "1", "min": "1"}),
            "date": forms.DateInput(attrs={**BOOTSTRAP_TEXT, "type": "date"}),
            "description": forms.TextInput(attrs=BOOTSTRAP_TEXT),
            "payer": forms.TextInput(attrs=BOOTSTRAP_TEXT),
            "reference": forms.TextInput(attrs=BOOTSTRAP_TEXT),
        }

