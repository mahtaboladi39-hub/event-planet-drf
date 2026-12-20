from django.db import migrations, models
from django.db.models import Q


def move_legacy_first_stage(apps, schema_editor):
    Registration = apps.get_model("core", "Registration")
    Stage = apps.get_model("core", "Stage")
    for registration in Registration.objects.filter(scope="FIRST_STAGE", stage__isnull=True):
        stage = Stage.objects.filter(event_id=registration.event_id).order_by("order").first()
        if stage:
            registration.stage_id = stage.id
            registration.scope = "STAGE"
            registration.save(update_fields=["stage", "scope"])


class Migration(migrations.Migration):
    dependencies = [("core", "0008_registration_scope")]
    operations = [
        migrations.AddField(
            model_name="stage",
            name="capacity",
            field=models.PositiveIntegerField(default=30),
        ),
        migrations.AddField(
            model_name="registration",
            name="stage",
            field=models.ForeignKey(blank=True, null=True, on_delete=models.deletion.CASCADE, related_name="registrations", to="core.stage"),
        ),
        migrations.AlterField(
            model_name="registration",
            name="scope",
            field=models.CharField(choices=[("EVENT", "Whole event"), ("STAGE", "Specific stage"), ("FIRST_STAGE", "First stage only")], default="EVENT", max_length=12),
        ),
        migrations.RemoveConstraint(model_name="registration", name="unique_registration_per_event"),
        migrations.RunPython(move_legacy_first_stage, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="registration",
            constraint=models.UniqueConstraint(fields=("event", "participant", "stage"), name="unique_registration_per_stage"),
        ),
        migrations.AddConstraint(
            model_name="registration",
            constraint=models.UniqueConstraint(condition=Q(stage__isnull=True), fields=("event", "participant"), name="unique_event_registration"),
        ),
    ]
