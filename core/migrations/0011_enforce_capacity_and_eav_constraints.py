from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0010_alter_stage_capacity"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="event",
            constraint=models.CheckConstraint(condition=models.Q(("capacity__gte", 1)), name="event_capacity_min_1"),
        ),
        migrations.AddConstraint(
            model_name="stage",
            constraint=models.CheckConstraint(condition=models.Q(("capacity__gte", 1)), name="stage_capacity_min_1"),
        ),
        migrations.AddConstraint(
            model_name="eventattributevalue",
            constraint=models.CheckConstraint(
                condition=(
                    models.Q(("value_bool__isnull", True), ("value_date__isnull", True), ("value_int__isnull", True), ("value_str__isnull", False))
                    | models.Q(("value_bool__isnull", True), ("value_date__isnull", True), ("value_int__isnull", False), ("value_str__isnull", True))
                    | models.Q(("value_bool__isnull", False), ("value_date__isnull", True), ("value_int__isnull", True), ("value_str__isnull", True))
                    | models.Q(("value_bool__isnull", True), ("value_date__isnull", False), ("value_int__isnull", True), ("value_str__isnull", True))
                ),
                name="event_attr_exactly_one_value",
            ),
        ),
    ]
