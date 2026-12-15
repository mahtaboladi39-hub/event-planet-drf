from django.db import migrations


def add_default_attributes(apps, schema_editor):
    Attribute = apps.get_model("core", "Attribute")
    defaults = [
        ("تعداد دورها", "number-of-rounds", "INTEGER", "تعداد دور یا مرحله‌های رقابت"),
        ("نوع دور", "round-type", "STRING", "مثلاً حذفی، گروهی یا امتیازی"),
        ("بستر برگزاری", "platform", "STRING", "نام پلتفرم یا محل برگزاری"),
        ("حضور الزامی", "attendance-required", "BOOLEAN", "آیا حضور شرکت‌کننده الزامی است؟"),
        ("سطح سختی", "difficulty-level", "STRING", "سطح مناسب برای کارگاه یا دوره"),
        ("رشته ورزشی", "sport-type", "STRING", "رشته ورزشی رویداد"),
        ("گروه سنی", "age-group", "STRING", "گروه سنی مجاز برای شرکت"),
        ("گروه جنسیتی", "gender-group", "STRING", "گروه جنسیتی رویداد ورزشی"),
    ]
    for name, slug, value_type, description in defaults:
        Attribute.objects.get_or_create(
            name=name,
            defaults={"slug": slug, "value_type": value_type, "description": description},
        )


class Migration(migrations.Migration):
    dependencies = [("core", "0002_alter_feedback_rating")]

    operations = [migrations.RunPython(add_default_attributes, migrations.RunPython.noop)]
