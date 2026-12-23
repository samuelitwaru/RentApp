from decimal import Decimal

import django.core.validators
from django.db import migrations, models
from django.db.models import F


def backfill_unit_price(apps, schema_editor):
    Expense = apps.get_model("expenses", "Expense")
    Expense.objects.filter(unit_price__isnull=True).update(quantity=1, unit_price=F("amount"))


class Migration(migrations.Migration):
    dependencies = [
        ("expenses", "0003_project"),
    ]

    operations = [
        migrations.AddField(
            model_name="expense",
            name="quantity",
            field=models.DecimalField(
                decimal_places=2,
                default=1,
                max_digits=10,
                validators=[django.core.validators.MinValueValidator(Decimal("0.01"))],
            ),
        ),
        migrations.AddField(
            model_name="expense",
            name="unit_price",
            field=models.DecimalField(decimal_places=0, max_digits=12, null=True),
        ),
        migrations.RunPython(backfill_unit_price, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="expense",
            name="unit_price",
            field=models.DecimalField(
                decimal_places=0,
                max_digits=12,
                validators=[django.core.validators.MinValueValidator(1)],
            ),
        ),
    ]
