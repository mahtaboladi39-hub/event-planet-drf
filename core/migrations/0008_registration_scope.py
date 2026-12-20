from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0007_event_category")]
    operations = [
        migrations.AddField(
            model_name="registration",
            name="scope",
            field=models.CharField(
                choices=[("EVENT", "Whole event"), ("FIRST_STAGE", "First stage only")],
                default="EVENT",
                max_length=12,
            ),
        ),
    ]
