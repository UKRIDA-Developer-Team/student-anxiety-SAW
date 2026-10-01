from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("analysis", "0002_uuid_keys_and_project_owner"),
    ]

    operations = [
        migrations.AddField(
            model_name="alternative",
            name="external_ref",
            field=models.CharField(blank=True, max_length=255, null=True),
        ),
        migrations.AddField(
            model_name="alternativecriterionvalue",
            name="source",
            field=models.CharField(
                choices=[("manual", "Manual"), ("import", "Import")],
                default="manual",
                max_length=10,
            ),
        ),
    ]