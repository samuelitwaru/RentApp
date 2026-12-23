from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase

from core.models import Property

from .models import DEFAULT_CATEGORIES, Expense, ExpenseCategory


class DefaultCategoriesTests(TestCase):
    def test_default_categories_seeded_by_migration(self):
        names = set(ExpenseCategory.objects.values_list("name", flat=True))
        for name, _ in DEFAULT_CATEGORIES:
            self.assertIn(name, names)


class ExpenseValidationTests(TestCase):
    def setUp(self):
        self.property = Property.objects.create(name="Test Property")
        self.category = ExpenseCategory.objects.first()

    def test_negative_amount_rejected(self):
        expense = Expense(
            property=self.property,
            category=self.category,
            amount=-1,
            date=date.today(),
            description="Broken pipe",
        )
        with self.assertRaises(ValidationError):
            expense.full_clean()

    def test_description_required(self):
        expense = Expense(
            property=self.property,
            category=self.category,
            amount=50_000,
            date=date.today(),
            description="",
        )
        with self.assertRaises(ValidationError):
            expense.full_clean()


class ProjectTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        from .models import Project

        self.user = get_user_model().objects.create_user("landlord", password="pw")
        self.client.force_login(self.user)
        self.property = Property.objects.create(name="Test Property")
        self.category = ExpenseCategory.objects.first()
        self.project = Project.objects.create(name="Roof renovation", description="Replace iron sheets")
        self.Project = Project

    def _expense(self, project=None, amount=100_000):
        return Expense.objects.create(
            property=self.property,
            category=self.category,
            project=project,
            amount=amount,
            date=date.today(),
            description="Iron sheets",
        )

    def test_create_project_via_form(self):
        resp = self.client.post(
            "/projects/new/", {"name": "Fence", "description": "Perimeter wall"}
        )
        self.assertRedirects(resp, "/projects/")
        self.assertTrue(self.Project.objects.filter(name="Fence").exists())

    def test_record_expense_against_project(self):
        resp = self.client.post(
            "/expenses/new/",
            {
                "property": self.property.pk,
                "category": self.category.pk,
                "project": self.project.pk,
                "amount": 250000,
                "date": date.today().isoformat(),
                "description": "Labour",
            },
        )
        self.assertRedirects(resp, "/expenses/")
        self.assertEqual(Expense.objects.get().project, self.project)

    def test_project_is_optional(self):
        expense = self._expense()
        expense.full_clean(exclude=["recorded_by"])
        self.assertIsNone(expense.project)

    def test_expense_list_filters_by_project(self):
        in_project = self._expense(project=self.project)
        other = self._expense()
        resp = self.client.get(f"/expenses/?project={self.project.pk}")
        self.assertIn(in_project, resp.context["expenses"])
        self.assertNotIn(other, resp.context["expenses"])

    def test_project_list_shows_totals(self):
        self._expense(project=self.project, amount=100_000)
        self._expense(project=self.project, amount=50_000)
        resp = self.client.get("/projects/")
        project = resp.context["projects"][0]
        self.assertEqual(project.expense_count, 2)
        self.assertEqual(project.total_spent, 150_000)

    def test_project_with_expenses_cannot_be_deleted(self):
        self._expense(project=self.project)
        resp = self.client.post(f"/projects/{self.project.pk}/delete/")
        self.assertRedirects(resp, "/projects/")
        self.assertTrue(self.Project.objects.filter(pk=self.project.pk).exists())

    def test_empty_project_can_be_deleted(self):
        self.client.post(f"/projects/{self.project.pk}/delete/")
        self.assertFalse(self.Project.objects.filter(pk=self.project.pk).exists())
