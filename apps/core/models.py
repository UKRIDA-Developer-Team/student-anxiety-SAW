from django.db import models


class QuestionSection(models.Model):
    code = models.SlugField(unique=True)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.title


class Question(models.Model):
    class QuestionType(models.TextChoices):
        FACTOR = "factor", "Factor"
        SYMPTOM = "symptom", "Symptom"

    section = models.ForeignKey(
        QuestionSection, on_delete=models.CASCADE, related_name="questions"
    )
    code = models.SlugField(unique=True)
    text = models.TextField()
    hint = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    factor_key = models.CharField(max_length=64, blank=True)
    question_type = models.CharField(
        max_length=16, choices=QuestionType.choices, default=QuestionType.FACTOR
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.code}: {self.text[:50]}"


class QuestionOption(models.Model):
    question = models.ForeignKey(
        Question, on_delete=models.CASCADE, related_name="options"
    )
    code = models.CharField(max_length=4)  # A,B,C,D
    label = models.CharField(max_length=255)
    value = models.IntegerField()
    weight = models.FloatField(null=True, blank=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.question.code}-{self.code}"


class Feedback(models.Model):
    class Category(models.TextChoices):
        PENGALAMAN = "pengalaman", "Pengalaman Penggunaan"
        AKURASI = "akurasi", "Akurasi Hasil Asesmen"
        SARAN = "saran", "Saran Fitur Baru"
        BUG = "bug", "Kendala Teknis / Bug"

    class Satisfaction(models.TextChoices):
        SANGAT = "sangat", "Sangat Puas & Terbantu"
        PUAS = "puas", "Puas & Informatif"
        CUKUP = "cukup", "Cukup Puas"
        KURANG = "kurang", "Kurang Puas"

    class Status(models.TextChoices):
        TIM_TEKNIS = "tim_teknis", "Ditangani Tim Teknis"

    name = models.CharField(max_length=255, blank=True, null=True)
    email = models.EmailField(max_length=255, blank=True, null=True)
    category = models.CharField(max_length=32, choices=Category.choices)
    satisfaction = models.CharField(
        max_length=32, choices=Satisfaction.choices, blank=True, null=True
    )
    status = models.CharField(
        max_length=32, choices=Status.choices, blank=True, null=True
    )
    message = models.TextField()
    created_at = models.DateTimeField()

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            # Halaman review feedback: urutan terbaru + filter kategori/kepuasan.
            models.Index(fields=["created_at"], name="feedback_created_idx"),
            models.Index(fields=["category", "created_at"], name="feedback_cat_created_idx"),
            models.Index(fields=["satisfaction"], name="feedback_satisfaction_idx"),
        ]

    def __str__(self):
        return f"Feedback {self.pk} - {self.category}"
