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
                "quantity": "1",
                "unit_price": 250000,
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


class QuantityUnitPriceTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        self.user = get_user_model().objects.create_user("landlord", password="pw")
        self.client.force_login(self.user)
        self.property = Property.objects.create(name="Test Property")
        self.category = ExpenseCategory.objects.first()

    def _post(self, quantity, unit_price):
        return self.client.post(
            "/expenses/new/",
            {
                "property": self.property.pk,
                "category": self.category.pk,
                "quantity": quantity,
                "unit_price": unit_price,
                "date": date.today().isoformat(),
                "description": "Cement bags",
            },
        )

    def test_amount_is_quantity_times_unit_price(self):
        resp = self._post("10", "38000")
        self.assertRedirects(resp, "/expenses/")
        expense = Expense.objects.get()
        self.assertEqual(expense.quantity, 10)
        self.assertEqual(expense.unit_price, 38_000)
        self.assertEqual(expense.amount, 380_000)

    def test_fractional_quantity_rounds_to_whole_shillings(self):
        self._post("2.5", "4999")
        self.assertEqual(Expense.objects.get().amount, 12_498)  # 12,497.5 rounds half up

    def test_zero_or_negative_quantity_rejected(self):
        for qty in ("0", "-1"):
            resp = self._post(qty, "1000")
            self.assertEqual(resp.status_code, 200)
            self.assertIn("quantity", resp.context["form"].errors)
        self.assertFalse(Expense.objects.exists())

    def test_zero_unit_price_rejected(self):
        resp = self._post("1", "0")
        self.assertIn("unit_price", resp.context["form"].errors)

    def test_total_below_one_shilling_rejected(self):
        resp = self._post("0.01", "1")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].non_field_errors())
        self.assertFalse(Expense.objects.exists())

    def test_editing_recomputes_amount(self):
        self._post("2", "1000")
        expense = Expense.objects.get()
        self.client.post(
            f"/expenses/{expense.pk}/edit/",
            {
                "property": self.property.pk,
                "category": self.category.pk,
                "quantity": "3",
                "unit_price": "1500",
                "date": date.today().isoformat(),
                "description": "Cement bags",
            },
        )
        expense.refresh_from_db()
        self.assertEqual(expense.amount, 4_500)

    def test_creating_with_amount_only_defaults_to_quantity_one(self):
        expense = Expense.objects.create(
            property=self.property,
            category=self.category,
            amount=75_000,
            date=date.today(),
            description="Legacy-style expense",
        )
        self.assertEqual(expense.quantity, 1)
        self.assertEqual(expense.unit_price, 75_000)
        self.assertEqual(expense.amount, 75_000)

    def test_list_shows_quantity_breakdown(self):
        self._post("4", "25000")
        resp = self.client.get("/expenses/")
        self.assertContains(resp, "4 × UGX 25,000")


class ProjectIncomeTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        from .models import Project, ProjectIncome

        self.Project, self.ProjectIncome = Project, ProjectIncome
        self.user = get_user_model().objects.create_user("landlord", password="pw")
        self.client.force_login(self.user)
        self.property = Property.objects.create(name="Test Property")
        self.category = ExpenseCategory.objects.first()
        self.project = Project.objects.create(name="Event hall hire")
        self.other = Project.objects.create(name="Borehole")

    def _income(self, project, amount, **kwargs):
        return self.ProjectIncome.objects.create(
            project=project, amount=amount, date=date.today(), description="Hire fee", **kwargs
        )

    def _expense(self, project, amount):
        return Expense.objects.create(
            property=self.property,
            category=self.category,
            project=project,
            amount=amount,
            date=date.today(),
            description="Chairs",
        )

    def test_record_income_redirects_to_project(self):
        resp = self.client.post(
            "/project-incomes/new/",
            {
                "project": self.project.pk,
                "amount": "300000",
                "date": "2026-12-20",
                "description": "Wedding booking",
                "payer": "J. Okello",
            },
        )
        self.assertRedirects(resp, f"/projects/{self.project.pk}/")
        income = self.ProjectIncome.objects.get()
        self.assertEqual(income.amount, 300_000)
        self.assertEqual(income.date, date(2026, 12, 20))
        self.assertEqual(income.recorded_by, self.user)
        self.assertIsNotNone(income.created_at)

    def test_income_validation(self):
        resp = self.client.post(
            "/project-incomes/new/",
            {"project": self.project.pk, "amount": "0", "date": "", "description": ""},
        )
        errors = resp.context["form"].errors
        for field in ("amount", "date", "description"):
            self.assertIn(field, errors)
        self.assertFalse(self.ProjectIncome.objects.exists())

    def test_new_forms_default_date_to_today_and_prefill_project(self):
        from django.utils import timezone

        resp = self.client.get(f"/project-incomes/new/?project={self.project.pk}")
        form = resp.context["form"]
        self.assertEqual(form.initial["date"], timezone.localdate())
        self.assertEqual(str(form.initial["project"]), str(self.project.pk))
        self.assertContains(resp, "Income date")
        resp = self.client.get(f"/expenses/new/?project={self.project.pk}")
        self.assertEqual(resp.context["form"].initial["date"], timezone.localdate())
        self.assertContains(resp, "Expense date")

    def test_edit_form_keeps_saved_date(self):
        income = self._income(self.project, 1000)
        income.date = date(2026, 1, 15)
        income.save()
        resp = self.client.get(f"/project-incomes/{income.pk}/edit/")
        self.assertEqual(resp.context["form"].initial["date"], date(2026, 1, 15))

    def test_project_totals_and_net_are_not_multiplied_by_joins(self):
        self._income(self.project, 300_000)
        self._income(self.project, 200_000)
        self._expense(self.project, 100_000)
        self._expense(self.project, 50_000)
        self._expense(self.project, 25_000)
        resp = self.client.get("/projects/")
        project = next(p for p in resp.context["projects"] if p.pk == self.project.pk)
        self.assertEqual(project.total_income, 500_000)
        self.assertEqual(project.total_spent, 175_000)
        self.assertEqual(project.net, 325_000)
        self.assertEqual(project.expense_count, 3)
        empty = next(p for p in resp.context["projects"] if p.pk == self.other.pk)
        self.assertEqual((empty.total_income, empty.total_spent, empty.net), (0, 0, 0))

    def test_project_detail_shows_incomes_expenses_and_net(self):
        self._income(self.project, 100_000)
        self._expense(self.project, 150_000)
        self._income(self.other, 999_000)
        resp = self.client.get(f"/projects/{self.project.pk}/")
        self.assertEqual(resp.context["project"].net, -50_000)
        self.assertEqual(len(resp.context["incomes"]), 1)
        self.assertContains(resp, "UGX -50,000")
        self.assertNotContains(resp, "999,000")

    def test_income_list_filters_and_totals(self):
        self._income(self.project, 100_000, payer="Alice")
        self._income(self.project, 50_000, payer="Bob")
        self._income(self.other, 70_000)
        resp = self.client.get(f"/project-incomes/?project={self.project.pk}")
        self.assertEqual(len(resp.context["incomes"]), 2)
        self.assertEqual(resp.context["filtered_total"], 150_000)
        resp = self.client.get("/project-incomes/?q=bob")
        self.assertEqual([i.payer for i in resp.context["incomes"]], ["Bob"])

    def test_project_with_income_cannot_be_deleted(self):
        self._income(self.project, 1000)
        resp = self.client.post(f"/projects/{self.project.pk}/delete/")
        self.assertRedirects(resp, "/projects/")
        self.assertTrue(self.Project.objects.filter(pk=self.project.pk).exists())

    def test_delete_income_returns_to_project(self):
        income = self._income(self.project, 1000)
        resp = self.client.post(f"/project-incomes/{income.pk}/delete/")
        self.assertRedirects(resp, f"/projects/{self.project.pk}/")
        self.assertFalse(self.ProjectIncome.objects.exists())

    def test_lists_show_recorded_column(self):
        self._income(self.project, 1000)
        self._expense(self.project, 1000)
        self.assertContains(self.client.get("/project-incomes/"), "Recorded")
        self.assertContains(self.client.get("/expenses/"), "Recorded")
        self.client.get("/expenses/?sort=recorded&dir=desc")  # sort key is accepted


class ExpenseFormDefaultsFromLastExpenseTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        from core.models import Unit

        from .models import Project

        self.client.force_login(get_user_model().objects.create_user("landlord", password="pw"))
        self.prop_a = Property.objects.create(name="Block A")
        self.prop_b = Property.objects.create(name="Block B")
        self.unit_b = Unit.objects.create(property=self.prop_b, name="B2", monthly_rent=300_000)
        self.cat_1, self.cat_2 = ExpenseCategory.objects.all()[:2]
        self.project_1 = Project.objects.create(name="Roof")
        self.project_2 = Project.objects.create(name="Fence")

    def _create(self, prop, category, unit=None, project=None):
        return Expense.objects.create(
            property=prop, unit=unit, category=category, project=project,
            amount=1000, date=date(2026, 1, 1), description="x",
        )

    def test_no_previous_expense_leaves_fields_blank(self):
        initial = self.client.get("/expenses/new/").context["form"].initial
        for field in ("property", "unit", "category", "project"):
            self.assertIsNone(initial.get(field))

    def test_prefills_from_most_recently_recorded_expense(self):
        self._create(self.prop_a, self.cat_1, project=self.project_1)
        # Recorded later but with an earlier expense date: "last recorded" means entry time.
        latest = self._create(self.prop_b, self.cat_2, unit=self.unit_b, project=self.project_2)
        latest.date = date(2020, 1, 1)
        latest.save()
        resp = self.client.get("/expenses/new/")
        initial = resp.context["form"].initial
        self.assertEqual(initial["property"], self.prop_b.pk)
        self.assertEqual(initial["unit"], self.unit_b.pk)
        self.assertEqual(initial["category"], self.cat_2.pk)
        self.assertEqual(initial["project"], self.project_2.pk)
        self.assertContains(resp, f'<option value="{self.prop_b.pk}" selected>')

    def test_blank_unit_and_project_carry_over_as_blank(self):
        self._create(self.prop_b, self.cat_1, unit=self.unit_b, project=self.project_1)
        self._create(self.prop_a, self.cat_2)
        initial = self.client.get("/expenses/new/").context["form"].initial
        self.assertIsNone(initial["unit"])
        self.assertIsNone(initial["project"])

    def test_project_in_link_overrides_last_expense(self):
        self._create(self.prop_a, self.cat_1, project=self.project_1)
        initial = self.client.get(f"/expenses/new/?project={self.project_2.pk}").context["form"].initial
        self.assertEqual(str(initial["project"]), str(self.project_2.pk))
        self.assertEqual(initial["property"], self.prop_a.pk)

    def test_edit_form_is_not_affected(self):
        first = self._create(self.prop_a, self.cat_1)
        self._create(self.prop_b, self.cat_2)
        initial = self.client.get(f"/expenses/{first.pk}/edit/").context["form"].initial
        self.assertEqual(initial["property"], self.prop_a.pk)


class IncomeFormDefaultsFromLastIncomeTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        from .models import Project, ProjectIncome

        self.ProjectIncome = ProjectIncome
        self.client.force_login(get_user_model().objects.create_user("landlord", password="pw"))
        self.project_1 = Project.objects.create(name="Hall hire")
        self.project_2 = Project.objects.create(name="Borehole water sales")

    def _create(self, project, when=date(2026, 1, 1)):
        return self.ProjectIncome.objects.create(
            project=project, amount=1000, date=when, description="x"
        )

    def test_no_previous_income_leaves_project_blank(self):
        initial = self.client.get("/project-incomes/new/").context["form"].initial
        self.assertIsNone(initial.get("project"))

    def test_prefills_project_from_most_recently_recorded_income(self):
        self._create(self.project_1, when=date(2026, 12, 1))
        self._create(self.project_2, when=date(2020, 1, 1))  # entered last, older income date
        resp = self.client.get("/project-incomes/new/")
        self.assertEqual(resp.context["form"].initial["project"], self.project_2.pk)
        self.assertContains(resp, f'<option value="{self.project_2.pk}" selected>')

    def test_project_in_link_overrides_last_income(self):
        self._create(self.project_1)
        initial = self.client.get(f"/project-incomes/new/?project={self.project_2.pk}").context["form"].initial
        self.assertEqual(str(initial["project"]), str(self.project_2.pk))

    def test_edit_form_is_not_affected(self):
        first = self._create(self.project_1)
        self._create(self.project_2)
        initial = self.client.get(f"/project-incomes/{first.pk}/edit/").context["form"].initial
        self.assertEqual(initial["project"], self.project_1.pk)
