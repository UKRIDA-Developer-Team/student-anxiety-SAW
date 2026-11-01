from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import uuid


def seed_factor_settings(apps, schema_editor):
    FactorSetting = apps.get_model('analysis', 'FactorSetting')
    # Seed the six factors
    seeds = [
        ('study_hours_per_day', 'benefit'),
        ('academic_performance', 'cost'),
        ('sleep_hours', 'cost'),
        ('physical_activity', 'cost'),
        ('financial_stress', 'benefit'),
        ('family_expectation', 'benefit'),
    ]
    for factor_key, criterion_type in seeds:
        FactorSetting.objects.update_or_create(
            factor_key=factor_key,
            defaults={'criterion_type': criterion_type},
        )


def label_legacy_parameters(apps, schema_editor):
    ParameterSPK = apps.get_model('analysis', 'ParameterSPK')
    # Label existing rows as legacy
    for param in ParameterSPK.objects.all():
        if not param.model_name:
            param.model_name = 'legacy'
            param.save(update_fields=['model_name'])


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('analysis', '0004_parameterspk_assessmentresult'),
    ]

    operations = [
        migrations.CreateModel(
            name='FactorSetting',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('factor_key', models.SlugField(unique=True)),
                ('criterion_type', models.CharField(choices=[('benefit', 'Benefit'), ('cost', 'Cost')], max_length=10)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name='MiningDataset',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False, unique=True)),
                ('name', models.CharField(max_length=255)),
                ('file', models.FileField(upload_to='mining/datasets/%Y/%m/')),
                ('original_filename', models.CharField(max_length=255)),
                ('size_bytes', models.PositiveIntegerField()),
                ('row_count', models.PositiveIntegerField(default=0)),
                ('columns', models.JSONField(default=list)),
                ('profile', models.JSONField(default=dict)),
                ('preview', models.JSONField(default=list)),
                ('status', models.CharField(choices=[('uploaded', 'Uploaded'), ('invalid', 'Invalid')], default='uploaded', max_length=10)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('uploaded_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-created_at'],
            },
        ),
        migrations.AddField(
            model_name='parameterspk',
            name='created_by',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='parameterspk',
            name='dataset',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to='analysis.miningdataset'),
        ),
        migrations.AddField(
            model_name='parameterspk',
            name='model_name',
            field=models.CharField(blank=True, max_length=50, null=True),
        ),
        migrations.AddField(
            model_name='parameterspk',
            name='model_report',
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.RunPython(seed_factor_settings, reverse_code=migrations.RunPython.noop),
        migrations.RunPython(label_legacy_parameters, reverse_code=migrations.RunPython.noop),
    ]
