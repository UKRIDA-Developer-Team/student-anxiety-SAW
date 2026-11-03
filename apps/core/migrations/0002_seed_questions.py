# Generated migration for seeding questions

from django.db import migrations


def seed_questions(apps, schema_editor):
    QuestionSection = apps.get_model("core", "QuestionSection")
    Question = apps.get_model("core", "Question")
    QuestionOption = apps.get_model("core", "QuestionOption")

    # Section 1: Durasi Tidur
    s1, _ = QuestionSection.objects.get_or_create(
        code="section_01",
        defaults={"title": "Durasi Tidur", "description": "Durasi Tidur", "order": 1},
    )
    q1, _ = Question.objects.get_or_create(
        code="q01",
        defaults={
            "section": s1,
            "text": "Berapa rata-rata durasi tidur Anda setiap malam?",
            "hint": "Dihitung saat benar-benar terlelap hingga pagi.",
            "order": 1,
            "factor_key": "sleep_hours",
            "question_type": "factor",
            "is_active": True,
        },
    )
    for code, label, val, ord in [
        ("A", "< 5 jam", 3, 0),
        ("B", "5-6 jam", 2, 1),
        ("C", "7-8 jam", 0, 2),
        ("D", "> 9 jam", 1, 3),
    ]:
        QuestionOption.objects.get_or_create(
            question=q1,
            code=code,
            defaults={"label": label, "value": val, "order": ord},
        )

    # Section 2: Latensi Tidur
    s2, _ = QuestionSection.objects.get_or_create(
        code="section_02",
        defaults={"title": "Latensi Tidur", "description": "Latensi Tidur", "order": 2},
    )
    q2, _ = Question.objects.get_or_create(
        code="q02",
        defaults={
            "section": s2,
            "text": "Berapa lama waktu yang Anda butuhkan untuk mulai tidur?",
            "hint": "Indikator latensi permulaan tidur (Sleep Onset Latency).",
            "order": 1,
            "factor_key": "sleep_hours",
            "question_type": "factor",
            "is_active": True,
        },
    )
    for code, label, val, ord in [
        ("A", "< 15 menit", 0, 0),
        ("B", "15-30 mnt", 1, 1),
        ("C", "30-60 mnt", 2, 2),
        ("D", "> 1 jam", 3, 3),
    ]:
        QuestionOption.objects.get_or_create(
            question=q2,
            code=code,
            defaults={"label": label, "value": val, "order": ord},
        )

    # Section 3: Gangguan Tidur
    s3, _ = QuestionSection.objects.get_or_create(
        code="section_03",
        defaults={"title": "Gangguan Tidur", "description": "Gangguan Tidur", "order": 3},
    )
    q3, _ = Question.objects.get_or_create(
        code="q03",
        defaults={
            "section": s3,
            "text": "Seberapa sering Anda terbangun di tengah malam?",
            "hint": "Termasuk ke kamar kecil, mimpi buruk, atau tanpa sebab.",
            "order": 1,
            "factor_key": "sleep_hours",
            "question_type": "factor",
            "is_active": True,
        },
    )
    for code, label, val, ord in [
        ("A", "Tdk pernah", 0, 0),
        ("B", "1 kali", 1, 1),
        ("C", "2-3 kali", 2, 2),
        ("D", "> 3 kali", 3, 3),
    ]:
        QuestionOption.objects.get_or_create(
            question=q3,
            code=code,
            defaults={"label": label, "value": val, "order": ord},
        )

    # Section 4: Kebugaran Pagi
    s4, _ = QuestionSection.objects.get_or_create(
        code="section_04",
        defaults={"title": "Kebugaran Pagi", "description": "Kebugaran Pagi", "order": 4},
    )
    q4, _ = Question.objects.get_or_create(
        code="q04",
        defaults={
            "section": s4,
            "text": "Bagaimana perasaan tubuh Anda saat bangun pagi?",
            "hint": "Kondisi energi fisik dan kejernihan pikiran 30 menit awal bangun.",
            "order": 1,
            "factor_key": "physical_activity",
            "question_type": "factor",
            "is_active": True,
        },
    )
    for code, label, val, ord in [
        ("A", "Segar bugar", 0, 0),
        ("B", "Cukup baik", 1, 1),
        ("C", "Masih lelah", 2, 2),
        ("D", "Pusing lemas", 3, 3),
    ]:
        QuestionOption.objects.get_or_create(
            question=q4,
            code=code,
            defaults={"label": label, "value": val, "order": ord},
        )

    # Section 5: Higienitas Layar
    s5, _ = QuestionSection.objects.get_or_create(
        code="section_05",
        defaults={"title": "Higienitas Layar", "description": "Higienitas Layar", "order": 5},
    )
    q5, _ = Question.objects.get_or_create(
        code="q05",
        defaults={
            "section": s5,
            "text": "Apakah Anda sering menggunakan layar sebelum tidur?",
            "hint": "Paparan layar menyala menghambat pelepasan melatonin tubuh.",
            "order": 1,
            "factor_key": "study_hours_per_day",
            "question_type": "factor",
            "is_active": True,
        },
    )
    for code, label, val, ord in [
        ("A", "Tdk pernah", 0, 0),
        ("B", "Jarang <15m", 1, 1),
        ("C", "Sering 30-60m", 2, 2),
        ("D", "Selalu terlelap", 3, 3),
    ]:
        QuestionOption.objects.get_or_create(
            question=q5,
            code=code,
            defaults={"label": label, "value": val, "order": ord},
        )


def unseed_questions(apps, schema_editor):
    QuestionSection = apps.get_model("core", "QuestionSection")
    QuestionSection.objects.filter(code__in=["section_01", "section_02", "section_03", "section_04", "section_05"]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_questions, reverse_code=unseed_questions),
    ]
