from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, ProtectedError, Sum
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from core.models import Property
from core.sorting import sort_queryset
from .forms import ExpenseCategoryForm, ExpenseForm, ProjectForm
from .models import Expense, ExpenseCategory, Project

EXPENSE_SORT_FIELDS = {
    "date": "date",
    "property": "property__name",
    "category": "category__name",
    "project": "project__name",
    "description": "description",
    "amount": "amount",
}

PROJECT_SORT_FIELDS = {
    "name": "name",
    "expense_count": "expense_count",
    "total_spent": "total_spent",
}

CATEGORY_SORT_FIELDS = {
    "name": "name",
    "description": "description",
}


class ExpenseListView(LoginRequiredMixin, ListView):
    model = Expense
    template_name = "expenses/expense_list.html"
    context_object_name = "expenses"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related("property", "unit", "category", "project")
        params = self.request.GET
        if params.get("property"):
            qs = qs.filter(property_id=params["property"])
        if params.get("category"):
            qs = qs.filter(category_id=params["category"])
        if params.get("project"):
            qs = qs.filter(project_id=params["project"])
        if params.get("date_from"):
            qs = qs.filter(date__gte=params["date_from"])
        if params.get("date_to"):
            qs = qs.filter(date__lte=params["date_to"])
        return sort_queryset(self.request, qs, EXPENSE_SORT_FIELDS)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["properties"] = Property.objects.all()
        context["categories"] = ExpenseCategory.objects.all()
        context["projects"] = Project.objects.all()
        return context


class ExpenseCreateView(LoginRequiredMixin, CreateView):
    model = Expense
    form_class = ExpenseForm
    template_name = "generic_form.html"
    success_url = reverse_lazy("expense_list")
    extra_context = {"title": "Record expense"}

    def form_valid(self, form):
        form.instance.recorded_by = self.request.user
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, **self.extra_context)


class ExpenseUpdateView(LoginRequiredMixin, UpdateView):
    model = Expense
    form_class = ExpenseForm
    template_name = "generic_form.html"
    success_url = reverse_lazy("expense_list")

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, title="Edit expense")


class ExpenseDeleteView(LoginRequiredMixin, DeleteView):
    model = Expense
    template_name = "generic_confirm_delete.html"
    success_url = reverse_lazy("expense_list")


class ExpenseCategoryListView(LoginRequiredMixin, ListView):
    model = ExpenseCategory
    template_name = "expenses/category_list.html"
    context_object_name = "categories"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset()
        return sort_queryset(self.request, qs, CATEGORY_SORT_FIELDS)


class ExpenseCategoryCreateView(LoginRequiredMixin, CreateView):
    model = ExpenseCategory
    form_class = ExpenseCategoryForm
    template_name = "generic_form.html"
    success_url = reverse_lazy("expense_category_list")
    extra_context = {"title": "Add expense category"}

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, **self.extra_context)


class ExpenseCategoryUpdateView(LoginRequiredMixin, UpdateView):
    model = ExpenseCategory
    form_class = ExpenseCategoryForm
    template_name = "generic_form.html"
    success_url = reverse_lazy("expense_category_list")

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, title="Edit expense category")


class ExpenseCategoryDeleteView(LoginRequiredMixin, DeleteView):
    model = ExpenseCategory
    template_name = "generic_confirm_delete.html"
    success_url = reverse_lazy("expense_category_list")


class ProjectListView(LoginRequiredMixin, ListView):
    model = Project
    template_name = "expenses/project_list.html"
    context_object_name = "projects"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().annotate(
            expense_count=Count("expenses"), total_spent=Sum("expenses__amount")
        )
        if self.request.GET.get("q"):
            qs = qs.filter(name__icontains=self.request.GET["q"])
        return sort_queryset(self.request, qs, PROJECT_SORT_FIELDS, default="name")


class ProjectCreateView(LoginRequiredMixin, CreateView):
    model = Project
    form_class = ProjectForm
    template_name = "generic_form.html"
    success_url = reverse_lazy("project_list")

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, title="Add project")


class ProjectUpdateView(LoginRequiredMixin, UpdateView):
    model = Project
    form_class = ProjectForm
    template_name = "generic_form.html"
    success_url = reverse_lazy("project_list")

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, title="Edit project")


class ProjectDeleteView(LoginRequiredMixin, DeleteView):
    model = Project
    template_name = "generic_confirm_delete.html"
    success_url = reverse_lazy("project_list")

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                f"Can't delete project \"{self.object}\" because expenses are recorded against it.",
            )
            return redirect("project_list")
