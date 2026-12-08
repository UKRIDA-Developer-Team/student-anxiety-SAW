"""
Models for apps.analysis.

Domain: Simple Additive Weighting (SAW) decision support for student
anxiety handling. Criteria, weights and cost/benefit direction are all
admin-editable (no hardcoded 9-column schema) so a project can be
re-configured without touching code.

Two ways of running SAW are supported (see services/saw.py):
  1. Dataset-based: alternatives are rows from an already-validated
     dataset owned by another app (e.g. a "Data Mining" app). This app
     does not store or re-clean that data — it only references it.
  2. User-defined: alternatives are named entries created directly in
     this app (Alternative + AlternativeCriterionValue), for ad-hoc
     "what if" comparisons against the same criteria.
"""
import uuid

from django.conf import settings
from django.db import models


class Project(models.Model):
    """A named SAW workspace: its own criteria, alternatives and runs."""

    id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, primary_key=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="analysis_projects",
        blank=True,
        null=True,
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class Criterion(models.Model):
    """
    One SAW criterion (column). `type` decides the normalization formula:
      - benefit: (x - min) / (max - min)
      - cost:    (max - x) / (max - min)
    Results are clipped to [0, 1]. `name` must match the key used in the raw
    values dict/row passed into the SAW service functions (e.g. "sleep_hours").
    """

    class CriterionType(models.TextChoices):
        BENEFIT = "benefit", "Benefit"
        COST = "cost", "Cost"

    id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, primary_key=True)
    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="criteria"
    )
    name = models.CharField(
        max_length=100,
        help_text="Machine-readable key, must match the raw data column name.",
    )
    display_name = models.CharField(max_length=150, blank=True)
    type = models.CharField(max_length=10, choices=CriterionType.choices)
    weight = models.FloatField(
        help_text="SAW weight for this criterion (weights need not sum to 1; "
        "they are used as given)."
    )
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]
        unique_together = ("project", "name")

    def __str__(self):
        return f"{self.name} ({self.type}, w={self.weight})"


class Alternative(models.Model):
    """A user-defined, named alternative (manual criterion values)."""

    id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, primary_key=True)
    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="alternatives"
    )
    label = models.CharField(max_length=255)
    external_ref = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.label


class AlternativeCriterionValue(models.Model):
    """One raw criterion value for one user-defined Alternative."""

    id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, primary_key=True)
    alternative = models.ForeignKey(
        Alternative, on_delete=models.CASCADE, related_name="criterion_values"
    )
    criterion = models.ForeignKey(Criterion, on_delete=models.CASCADE)
    value = models.FloatField()
    source = models.CharField(
        max_length=10,
        choices=[("manual", "Manual"), ("import", "Import")],
        default="manual",
    )

    class Meta:
        unique_together = ("alternative", "criterion")

    def __str__(self):
        return f"{self.alternative.label} / {self.criterion.name} = {self.value}"


class RecommendationGroup(models.Model):
    """
    Admin-configurable "action group" (e.g. Belajar/Tidur/Olahraga/
    Konseling/Rekreasi) mapped to the criteria it is relevant to.
    Used only by insights.py, never by saw.py.
    """

    id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, primary_key=True)
    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="recommendation_groups"
    )
    name = models.CharField(max_length=150)
    threshold = models.FloatField(
        default=0.6,
        help_text="An alternative is recommended for this group when its "
        "average normalized score across the linked criteria is >= this "
        "value.",
    )
    criteria = models.ManyToManyField(Criterion, related_name="recommendation_groups")

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class AssessmentResult(models.Model):
    """
    Store results for student anxiety assessment (Opsi B extended output).
    """

    class DecisionCategory(models.TextChoices):
        # Current categories (derived from V only).
        RISIKO_TINGGI = "RISIKO_TINGGI", "Risiko Tinggi"
        RISIKO_SEDANG = "RISIKO_SEDANG", "Risiko Sedang"
        RISIKO_RENDAH = "RISIKO_RENDAH", "Risiko Rendah"
        # Legacy categories kept for old rows and admin filters. New rows
        # never write these values.
        TINDAK_LANJUT_SEGERA = "TINDAK_LANJUT_SEGERA", "Tindak Lanjut Segera"
        ASESMEN_LANJUTAN = "ASESMEN_LANJUTAN", "Asesmen Lanjutan"
        PENCEGAHAN_AKTIF = "PENCEGAHAN_AKTIF", "Pencegahan Aktif"
        PANTAU_BERKALA = "PANTAU_BERKALA", "Pantau Berkala"
        PANTAU_RUTIN = "PANTAU_RUTIN", "Pantau Rutin"

    id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, primary_key=True)
    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="assessment_results", null=True, blank=True
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="assessment_results",
        null=True,
        blank=True,
    )
    run = models.ForeignKey(
        "AnalysisRun", on_delete=models.SET_NULL, related_name="assessment_results", null=True, blank=True
    )
    parameter_version = models.ForeignKey(
        "ParameterSPK", on_delete=models.SET_NULL, null=True, blank=True
    )

    # Inputs
    inputs = models.JSONField(default=dict)
    # Raw factors and symptoms
    factors = models.JSONField(default=dict)
    symptoms = models.JSONField(default=dict)

    # SAW results
    V = models.FloatField(null=True, blank=True)
    factor_scores = models.JSONField(default=dict)  # r_i per factor
    factor_contributions = models.JSONField(default=dict)  # w_i * r_i
    dominant_factors = models.JSONField(default=list)

    # Symptom inputs (kept for legacy rows; new results do not write S).
    S = models.FloatField(null=True, blank=True)
    symptom_scores = models.JSONField(default=dict)

    # Decision
    decision_category = models.CharField(
        max_length=30, choices=DecisionCategory.choices, blank=True, null=True
    )
    # Removed from the decision logic; kept only so legacy rows stay readable.
    override = models.BooleanField(default=None, null=True, blank=True)
    override_reason = models.CharField(max_length=100, blank=True, null=True)
    alternative_scores = models.JSONField(default=None, null=True, blank=True)
    recommendations = models.JSONField(default=list)
    warnings = models.JSONField(default=list)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            # Dashboard & halaman hasil mengurutkan/menyaring berdasarkan created_at.
            models.Index(fields=["created_at"], name="assessment_created_idx"),
        ]

    def __str__(self):
        return f"Assessment {self.id} - {self.decision_category}"


class AnalysisRun(models.Model):
    """
    One execution of the SAW pipeline for a Project. Stores a snapshot
    of the criteria/weights/types actually used (for traceability, since
    those are admin-editable and can change later) plus the full result
    payload so results can be re-fetched without recomputation.
    """

    class SourceType(models.TextChoices):
        DATASET = "dataset", "Dataset rows"
        MANUAL = "manual", "User-defined alternatives"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, primary_key=True)
    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="runs"
    )
    source_type = models.CharField(max_length=10, choices=SourceType.choices)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PENDING
    )

    # Loose reference to externally-owned, already-validated dataset rows
    # (e.g. Data Mining app). This app does not store or re-clean that
    # data; it only records enough to know what was used.
    dataset_reference = models.JSONField(
        blank=True,
        null=True,
        help_text='e.g. {"source": "data_mining.StudentRecord", "ids": [1, 2, 3]}',
    )

    config_snapshot = models.JSONField(
        help_text="Criteria/weights/types used at run time, for traceability."
    )
    result = models.JSONField(
        blank=True,
        null=True,
        help_text="Full pipeline output: ranking + urgency levels + recommendations.",
    )
    error_message = models.TextField(blank=True)

    started_at = models.DateTimeField(blank=True, null=True)
    finished_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Run #{self.pk} ({self.project.name}, {self.status})"


class FactorSetting(models.Model):
    """Per-factor cost/benefit direction shared across all questions using that factor."""

    class CriterionType(models.TextChoices):
        BENEFIT = "benefit", "Benefit"
        COST = "cost", "Cost"

    factor_key = models.SlugField(unique=True)
    criterion_type = models.CharField(max_length=10, choices=CriterionType.choices)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.factor_key} ({self.criterion_type})"


class MiningDataset(models.Model):
    """Uploaded CSV dataset for mining/training SPK weights."""

    class Status(models.TextChoices):
        UPLOADED = "uploaded", "Uploaded"
        INVALID = "invalid", "Invalid"

    id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, primary_key=True)
    name = models.CharField(max_length=255)
    file = models.FileField(upload_to="mining/datasets/%Y/%m/")
    original_filename = models.CharField(max_length=255)
    size_bytes = models.PositiveIntegerField()
    row_count = models.PositiveIntegerField(default=0)
    columns = models.JSONField(default=list)
    profile = models.JSONField(default=dict)
    preview = models.JSONField(default=list)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.UPLOADED)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class ParameterSPK(models.Model):
    """
    Versioned parameters for SAW (Opsi B): active version used for scoring.
    Only one version should be active at a time.
    """

    id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, primary_key=True)
    version = models.CharField(max_length=50, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=False)
    n_samples = models.IntegerField(default=0)
    method = models.CharField(max_length=50, default="hybrid")
    alpha = models.FloatField(default=0.5)
    weights_data = models.JSONField(default=dict)
    weights_expert = models.JSONField(default=dict)
    weights_final = models.JSONField(default=dict)
    thresholds = models.JSONField(default=dict)
    validation_metrics = models.JSONField(default=dict)
    warnings = models.JSONField(default=list)
    config = models.JSONField(default=dict, blank=True)
    dataset = models.ForeignKey(MiningDataset, null=True, blank=True, on_delete=models.SET_NULL)
    model_name = models.CharField(max_length=50, null=True, blank=True)
    model_report = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            # Pemilihan parameter aktif dipakai pada tiap perhitungan asesmen.
            models.Index(fields=["is_active"], name="parameterspk_active_idx"),
        ]

    def __str__(self):
        status = "ACTIVE" if self.is_active else "inactive"
        return f"ParameterSPK {self.version} ({status})"

    def save(self, *args, **kwargs):
        if self.is_active:
            # Deactivate all other versions in a transaction
            from django.db import transaction

            with transaction.atomic():
                ParameterSPK.objects.filter(is_active=True).exclude(pk=self.pk).update(
                    is_active=False
                )
                super().save(*args, **kwargs)
        else:
            super().save(*args, **kwargs)
