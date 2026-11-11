from django.db import migrations

OLD_STUDY = "study_hours_per_day"
NEW_STUDY = "study_hours"
BURNOUT = "burnout_score"


def _rename_key(mapping):
    if isinstance(mapping, dict) and OLD_STUDY in mapping:
        mapping[NEW_STUDY] = mapping.pop(OLD_STUDY)
    return mapping


def _ensure_burnout(mapping):
    if isinstance(mapping, dict):
        mapping.setdefault(BURNOUT, 0.0)
    return mapping


def _walk_rename(value):
    if isinstance(value, dict):
        _rename_key(value)
        for key in list(value.keys()):
            _walk_rename(value[key])
    elif isinstance(value, list):
        for item in value:
            _walk_rename(item)


def _migrate_report(report):
    if not isinstance(report, dict):
        return report
    _walk_rename(report)
    for field in (
        "weights_data",
        "weights_expert",
        "weights_final",
        "feature_importances",
        "permutation_importance",
    ):
        if isinstance(report.get(field), dict):
            report[field].setdefault(BURNOUT, 0.0)
    return report


def _walk_rename_back(value):
    if isinstance(value, dict):
        if NEW_STUDY in value:
            value[OLD_STUDY] = value.pop(NEW_STUDY)
        for key in list(value.keys()):
            _walk_rename_back(value[key])
    elif isinstance(value, list):
        for item in value:
            _walk_rename_back(item)


def _migrate_report_back(report):
    if not isinstance(report, dict):
        return report
    _walk_rename_back(report)
    for field in (
        "weights_data",
        "weights_expert",
        "weights_final",
        "feature_importances",
        "permutation_importance",
    ):
        if isinstance(report.get(field), dict):
            report[field].pop(BURNOUT, None)
    return report


def forwards(apps, schema_editor):
    FactorSetting = apps.get_model("analysis", "FactorSetting")
    Criterion = apps.get_model("analysis", "Criterion")
    ParameterSPK = apps.get_model("analysis", "ParameterSPK")

    old_setting = FactorSetting.objects.filter(factor_key=OLD_STUDY).first()
    new_setting = FactorSetting.objects.filter(factor_key=NEW_STUDY).first()
    if old_setting and not new_setting:
        old_setting.factor_key = NEW_STUDY
        old_setting.save(update_fields=["factor_key"])
    elif old_setting and new_setting:
        old_setting.delete()
    FactorSetting.objects.get_or_create(
        factor_key=BURNOUT,
        defaults={"criterion_type": "benefit"},
    )

    for criterion in Criterion.objects.filter(name=OLD_STUDY):
        if Criterion.objects.filter(
            project_id=criterion.project_id, name=NEW_STUDY
        ).exclude(pk=criterion.pk).exists():
            continue
        criterion.name = NEW_STUDY
        criterion.save(update_fields=["name"])

    for param in ParameterSPK.objects.all():
        changed = []

        for field in ("weights_data", "weights_expert", "weights_final"):
            mapping = getattr(param, field)
            if isinstance(mapping, dict):
                _rename_key(mapping)
                _ensure_burnout(mapping)
                changed.append(field)

        report = _migrate_report(param.model_report or {})
        changed.append("model_report")

        if changed:
            param.weights_data = param.weights_data or {}
            param.weights_expert = param.weights_expert or {}
            param.weights_final = param.weights_final or {}
            param.model_report = report
            param.save(
                update_fields=[
                    "weights_data",
                    "weights_expert",
                    "weights_final",
                    "model_report",
                ]
            )


def backwards(apps, schema_editor):
    FactorSetting = apps.get_model("analysis", "FactorSetting")
    Criterion = apps.get_model("analysis", "Criterion")
    ParameterSPK = apps.get_model("analysis", "ParameterSPK")

    setting = FactorSetting.objects.filter(factor_key=NEW_STUDY).first()
    if setting and not FactorSetting.objects.filter(factor_key=OLD_STUDY).exists():
        setting.factor_key = OLD_STUDY
        setting.save(update_fields=["factor_key"])
    FactorSetting.objects.filter(factor_key=BURNOUT).delete()

    for criterion in Criterion.objects.filter(name=NEW_STUDY):
        if Criterion.objects.filter(
            project_id=criterion.project_id, name=OLD_STUDY
        ).exclude(pk=criterion.pk).exists():
            continue
        criterion.name = OLD_STUDY
        criterion.save(update_fields=["name"])

    for param in ParameterSPK.objects.all():
        for field in ("weights_data", "weights_expert", "weights_final"):
            mapping = getattr(param, field)
            if isinstance(mapping, dict):
                mapping.pop(BURNOUT, None)
                if NEW_STUDY in mapping:
                    mapping[OLD_STUDY] = mapping.pop(NEW_STUDY)
        _migrate_report_back(param.model_report or {})
        param.save(
            update_fields=[
                "weights_data",
                "weights_expert",
                "weights_final",
                "model_report",
            ]
        )


class Migration(migrations.Migration):

    dependencies = [
        ("analysis", "0006_assessmentresult_assessment_created_idx_and_more"),
    ]

    operations = [
        migrations.RunPython(forwards, reverse_code=backwards),
    ]
