import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0009_stage_capacity_and_registration_stage"),
    ]

    operations = [
        migrations.AlterField(
            model_name="stage",
            name="capacity",
            field=models.PositiveIntegerField(
                default=30,
                validators=[django.core.validators.MinValueValidator(1)],
            ),
        ),
    ]
