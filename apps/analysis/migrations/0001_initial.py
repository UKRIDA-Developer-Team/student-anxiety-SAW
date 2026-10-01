import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Project",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("name", models.CharField(max_length=255)),
                ("description", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="Criterion",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "name",
                    models.CharField(
                        help_text="Machine-readable key, must match the raw data column name.",
                        max_length=100,
                    ),
                ),
                ("display_name", models.CharField(blank=True, max_length=150)),
                (
                    "type",
                    models.CharField(
                        choices=[("benefit", "Benefit"), ("cost", "Cost")],
                        max_length=10,
                    ),
                ),
                (
                    "weight",
                    models.FloatField(
                        help_text="SAW weight for this criterion (weights need not sum to 1; they are used as given)."
                    ),
                ),
                ("order", models.PositiveIntegerField(default=0)),
                (
                    "project",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="criteria",
                        to="analysis.project",
                    ),
                ),
            ],
            options={
                "ordering": ["order", "id"],
                "unique_together": {("project", "name")},
            },
        ),
        migrations.CreateModel(
            name="Alternative",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("label", models.CharField(max_length=255)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "project",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="alternatives",
                        to="analysis.project",
                    ),
                ),
            ],
            options={"ordering": ["id"]},
        ),
        migrations.CreateModel(
            name="AlternativeCriterionValue",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("value", models.FloatField()),
                (
                    "alternative",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="criterion_values",
                        to="analysis.alternative",
                    ),
                ),
                (
                    "criterion",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to="analysis.criterion",
                    ),
                ),
            ],
            options={"unique_together": {("alternative", "criterion")}},
        ),
        migrations.CreateModel(
            name="RecommendationGroup",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("name", models.CharField(max_length=150)),
                (
                    "threshold",
                    models.FloatField(
                        default=0.6,
                        help_text="An alternative is recommended for this group when its average normalized score across the linked criteria is >= this value.",
                    ),
                ),
                (
                    "criteria",
                    models.ManyToManyField(
                        related_name="recommendation_groups", to="analysis.criterion"
                    ),
                ),
                (
                    "project",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="recommendation_groups",
                        to="analysis.project",
                    ),
                ),
            ],
            options={"ordering": ["id"]},
        ),
        migrations.CreateModel(
            name="AnalysisRun",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "source_type",
                    models.CharField(
                        choices=[
                            ("dataset", "Dataset rows"),
                            ("manual", "User-defined alternatives"),
                        ],
                        max_length=10,
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "Pending"),
                            ("running", "Running"),
                            ("completed", "Completed"),
                            ("failed", "Failed"),
                        ],
                        default="pending",
                        max_length=10,
                    ),
                ),
                (
                    "dataset_reference",
                    models.JSONField(
                        blank=True,
                        help_text='e.g. {"source": "data_mining.StudentRecord", "ids": [1, 2, 3]}',
                        null=True,
                    ),
                ),
                (
                    "config_snapshot",
                    models.JSONField(
                        help_text="Criteria/weights/types used at run time, for traceability."
                    ),
                ),
                (
                    "result",
                    models.JSONField(
                        blank=True,
                        help_text="Full pipeline output: ranking + urgency levels + recommendations.",
                        null=True,
                    ),
                ),
                ("error_message", models.TextField(blank=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "project",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="runs",
                        to="analysis.project",
                    ),
                ),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
