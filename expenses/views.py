from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, DecimalField, F, OuterRef, ProtectedError, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.models import Property
from core.sorting import sort_queryset
from .forms import ExpenseCategoryForm, ExpenseForm, ProjectForm, ProjectIncomeForm
from .models import Expense, ExpenseCategory, Project, ProjectIncome

EXPENSE_SORT_FIELDS = {
    "date": "date",
    "property": "property__name",
    "category": "category__name",
    "project": "project__name",
    "description": "description",
    "amount": "amount",
    "recorded": "created_at",
}

PROJECT_SORT_FIELDS = {
    "name": "name",
    "expense_count": "expense_count",
    "total_spent": "total_spent",
    "total_income": "total_income",
    "net": "net",
}

INCOME_SORT_FIELDS = {
    "date": "date",
    "project": "project__name",
    "description": "description",
    "payer": "payer",
    "amount": "amount",
    "recorded": "created_at",
}

MONEY = DecimalField(max_digits=14, decimal_places=0)


def _project_total(model):
    """Per-project sum of `model.amount` as a subquery (avoids join fan-out between incomes and expenses)."""
    totals = (
        model.objects.filter(project=OuterRef("pk"))
        .order_by()
        .values("project")
        .annotate(total=Sum("amount"))
        .values("total")
    )
    return Coalesce(Subquery(totals, output_field=MONEY), Value(0, output_field=MONEY))


def projects_with_totals():
    return Project.objects.annotate(
        expense_count=Count("expenses"),
        total_spent=_project_total(Expense),
        total_income=_project_total(ProjectIncome),
    ).annotate(net=F("total_income") - F("total_spent"))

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
    template_name = "expenses/expense_form.html"
    success_url = reverse_lazy("expense_list")
    extra_context = {"title": "Record expense"}

    def get_initial(self):
        initial = super().get_initial()
        # Pre-select property, unit, category and project from the most recently recorded expense.
        last = Expense.objects.order_by("-created_at", "-pk").first()
        if last:
            initial.update(
                property=last.property_id,
                unit=last.unit_id,
                category=last.category_id,
                project=last.project_id,
            )
        # A project passed in the link (e.g. "Record expense" on a project page) takes priority.
        project_id = self.request.GET.get("project")
        if project_id and project_id.isdigit():
            initial["project"] = project_id
        return initial

    def form_valid(self, form):
        form.instance.recorded_by = self.request.user
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, **self.extra_context)


class ExpenseUpdateView(LoginRequiredMixin, UpdateView):
    model = Expense
    form_class = ExpenseForm
    template_name = "expenses/expense_form.html"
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
        qs = projects_with_totals()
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
                f"Can't delete project \"{self.object}\" because expenses or incomes are recorded against it.",
            )
            return redirect("project_list")


class ProjectDetailView(LoginRequiredMixin, DetailView):
    template_name = "expenses/project_detail.html"
    context_object_name = "project"
    recent_limit = 10

    def get_queryset(self):
        return projects_with_totals()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        project = self.object
        context["incomes"] = project.incomes.all()[: self.recent_limit]
        context["income_count"] = project.incomes.count()
        context["expenses"] = project.expenses.select_related("property", "unit", "category")[
            : self.recent_limit
        ]
        context["recent_limit"] = self.recent_limit
        return context


class ProjectIncomeListView(LoginRequiredMixin, ListView):
    model = ProjectIncome
    template_name = "expenses/project_income_list.html"
    context_object_name = "incomes"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related("project")
        params = self.request.GET
        if params.get("project"):
            qs = qs.filter(project_id=params["project"])
        if params.get("date_from"):
            qs = qs.filter(date__gte=params["date_from"])
        if params.get("date_to"):
            qs = qs.filter(date__lte=params["date_to"])
        if params.get("q"):
            q = params["q"]
            qs = qs.filter(Q(description__icontains=q) | Q(payer__icontains=q) | Q(reference__icontains=q))
        return sort_queryset(self.request, qs, INCOME_SORT_FIELDS)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["projects"] = Project.objects.all()
        context["filtered_total"] = self.object_list.aggregate(total=Sum("amount"))["total"] or 0
        return context


class _IncomeSuccessMixin:
    def get_success_url(self):
        return reverse_lazy("project_detail", args=[self.object.project_id])


class ProjectIncomeCreateView(LoginRequiredMixin, _IncomeSuccessMixin, CreateView):
    model = ProjectIncome
    form_class = ProjectIncomeForm
    template_name = "generic_form.html"

    def get_initial(self):
        initial = super().get_initial()
        # Pre-select the project from the most recently recorded income.
        last = ProjectIncome.objects.order_by("-created_at", "-pk").first()
        if last:
            initial["project"] = last.project_id
        # A project passed in the link (e.g. "Record income" on a project page) takes priority.
        project_id = self.request.GET.get("project")
        if project_id and project_id.isdigit():
            initial["project"] = project_id
        return initial

    def form_valid(self, form):
        form.instance.recorded_by = self.request.user
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, title="Record project income")


class ProjectIncomeUpdateView(LoginRequiredMixin, _IncomeSuccessMixin, UpdateView):
    model = ProjectIncome
    form_class = ProjectIncomeForm
    template_name = "generic_form.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, title="Edit project income")


class ProjectIncomeDeleteView(LoginRequiredMixin, _IncomeSuccessMixin, DeleteView):
    model = ProjectIncome
    template_name = "generic_confirm_delete.html"
