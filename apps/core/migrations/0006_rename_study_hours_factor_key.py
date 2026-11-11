from django.db import migrations

OLD_STUDY = "study_hours_per_day"
NEW_STUDY = "study_hours"


def forwards(apps, schema_editor):
    Question = apps.get_model("core", "Question")
    Question.objects.filter(factor_key=OLD_STUDY).update(factor_key=NEW_STUDY)


def backwards(apps, schema_editor):
    Question = apps.get_model("core", "Question")
    Question.objects.filter(factor_key=NEW_STUDY).update(factor_key=OLD_STUDY)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0005_feedback_feedback_created_idx_and_more"),
    ]

    operations = [
        migrations.RunPython(forwards, reverse_code=backwards),
    ]
