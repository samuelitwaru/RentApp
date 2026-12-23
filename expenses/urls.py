from django.urls import path

from . import views

urlpatterns = [
    path("expenses/", views.ExpenseListView.as_view(), name="expense_list"),
    path("expenses/new/", views.ExpenseCreateView.as_view(), name="expense_create"),
    path("expenses/<int:pk>/edit/", views.ExpenseUpdateView.as_view(), name="expense_edit"),
    path("expenses/<int:pk>/delete/", views.ExpenseDeleteView.as_view(), name="expense_delete"),
    path("expense-categories/", views.ExpenseCategoryListView.as_view(), name="expense_category_list"),
    path(
        "expense-categories/new/",
        views.ExpenseCategoryCreateView.as_view(),
        name="expense_category_create",
    ),
    path(
        "expense-categories/<int:pk>/edit/",
        views.ExpenseCategoryUpdateView.as_view(),
        name="expense_category_edit",
    ),
    path(
        "expense-categories/<int:pk>/delete/",
        views.ExpenseCategoryDeleteView.as_view(),
        name="expense_category_delete",
    ),
    path("projects/", views.ProjectListView.as_view(), name="project_list"),
    path("projects/<int:pk>/", views.ProjectDetailView.as_view(), name="project_detail"),
    path("projects/new/", views.ProjectCreateView.as_view(), name="project_create"),
    path("projects/<int:pk>/edit/", views.ProjectUpdateView.as_view(), name="project_edit"),
    path("projects/<int:pk>/delete/", views.ProjectDeleteView.as_view(), name="project_delete"),
    path("project-incomes/", views.ProjectIncomeListView.as_view(), name="project_income_list"),
    path(
        "project-incomes/new/",
        views.ProjectIncomeCreateView.as_view(),
        name="project_income_create",
    ),
    path(
        "project-incomes/<int:pk>/edit/",
        views.ProjectIncomeUpdateView.as_view(),
        name="project_income_edit",
    ),
    path(
        "project-incomes/<int:pk>/delete/",
        views.ProjectIncomeDeleteView.as_view(),
        name="project_income_delete",
    ),
]
