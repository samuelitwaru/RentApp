from django.contrib import admin

from .models import Expense, ExpenseCategory, Project, ProjectIncome


@admin.register(ExpenseCategory)
class ExpenseCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "description")
    search_fields = ("name",)


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("name", "description")
    search_fields = ("name", "description")


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("description", "property", "unit", "category", "project", "quantity", "unit_price", "amount", "date")
    list_filter = ("category", "property", "project")
    search_fields = ("description", "vendor")
    readonly_fields = ("amount",)


@admin.register(ProjectIncome)
class ProjectIncomeAdmin(admin.ModelAdmin):
    list_display = ("description", "project", "amount", "date", "payer")
    list_filter = ("project",)
    search_fields = ("description", "payer", "reference")
