import os
from pathlib import Path

import pandas as pd

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.analysis.models import ParameterSPK
from apps.analysis.services import parameters
from apps.analysis.services.parameters import DEFAULT_THRESHOLDS, EXPERT_WEIGHTS
from apps.analysis.services import saw
from apps.analysis.services import mining


class Command(BaseCommand):
    help = 'Train SPK parameters (Opsi B). Computes data-driven weights and validation metrics.'

    def add_arguments(self, parser):
        parser.add_argument('--activate', action='store_true', help='Activate the new version')
        parser.add_argument('--dry-run', action='store_true', help='Run without saving')
        parser.add_argument('--alpha', type=float, default=None, help='Override alpha')
        parser.add_argument('--data-source', type=str, default=None, help='Data source (csv path)')
        parser.add_argument('--csv', type=str, default=None, help='Path to CSV file to use as cleaned data')
        parser.add_argument('--n-estimators', type=int, default=400, help='Number of trees for Random Forest')

    def handle(self, *args, **options):
        activate = options.get('activate', False)
        dry_run = options.get('dry_run', False)
        alpha_override = options.get('alpha')
        csv_path = options.get('csv') or options.get('data_source')
        n_estimators = options.get('n_estimators', 400)

        self.stdout.write(self.style.SUCCESS('Starting train_spk...'))

        # Try to load historical data from AssessmentResult first
        n_samples_db = 0
        try:
            from apps.analysis.models import AssessmentResult
            n_samples_db = AssessmentResult.objects.count()
        except Exception:
            pass

        data_warnings = []
        df = None
        source = None

        # Determine data source
        if not csv_path:
            base_dir = Path(settings.BASE_DIR)
            candidates = [
                base_dir / 'static' / 'dataset_example.csv',
                base_dir / 'raw_data' / 'dataset_example.csv',
                base_dir / 'data' / 'cleaned.csv',
                base_dir / 'dataset_example.csv',
            ]
            for c in candidates:
                if c.exists():
                    csv_path = str(c)
                    break

        if csv_path and os.path.exists(csv_path):
            try:
                try:
                    df = pd.read_csv(csv_path, encoding='utf-8-sig')
                except Exception:
                    df = pd.read_csv(csv_path, encoding='utf-8')
                df.columns = [str(c).strip().lower() for c in df.columns]
                source = csv_path
                self.stdout.write(self.style.SUCCESS(f'Loaded {len(df)} rows from {csv_path}'))
            except Exception as e:
                data_warnings.append(f'CSV_LOAD_ERROR:{e}')
        else:
            data_warnings.append('NO_CSV_DATA')

        n_samples = len(df) if df is not None else n_samples_db

        weights_expert = dict(EXPERT_WEIGHTS)

        if df is not None and len(df) > 0:
            try:
                report = mining.train_weights(df, expert_weights=weights_expert, alpha=alpha_override, n_estimators=n_estimators)
                weights_data = report.get('weights_data', weights_expert)
                weights_final = report.get('weights_final', weights_expert)
                alpha = report.get('alpha', alpha_override if alpha_override is not None else 0.5)
                method = report.get('model', 'random_forest')
                warnings = list(report.get('warnings', []))
                validation_metrics = {
                    'spearman_correlation': report.get('metrics', {}).get('spearman_v_anxiety', {}).get('rho'),
                    'p_value': report.get('metrics', {}).get('spearman_v_anxiety', {}).get('p_value'),
                    'status': 'computed',
                    'n_used': report.get('n_valid', n_samples),
                    'source': source,
                }
                validation_metrics.update(report.get('metrics', {}))
            except Exception as e:
                data_warnings.append(f'WEIGHT_COMPUTE_ERROR:{e}')
                weights_data = dict(weights_expert)
                weights_final = dict(weights_expert)
                total = sum(weights_final.values()) or 1.0
                weights_final = {k: v / total for k, v in weights_final.items()}
                if alpha_override is not None:
                    alpha = float(alpha_override)
                elif n_samples < 30:
                    alpha = 0.0
                elif n_samples < 100:
                    alpha = 0.3
                else:
                    alpha = 0.5
                method = 'hybrid_fallback'
                warnings = list(data_warnings)
                validation_metrics = {'status': 'pending', 'n_used': n_samples, 'source': source}
        else:
            if alpha_override is not None:
                alpha = float(alpha_override)
            elif n_samples < 30:
                alpha = 0.0
            elif n_samples < 100:
                alpha = 0.3
            else:
                alpha = 0.5
            weights_data = dict(weights_expert)
            weights_final = dict(weights_expert)
            total = sum(weights_final.values()) or 1.0
            weights_final = {k: v / total for k, v in weights_final.items()}
            method = 'expert_only'
            warnings = list(data_warnings) + (['INSUFFICIENT_DATA'] if n_samples < 30 else [])
            validation_metrics = {'status': 'pending', 'n_used': n_samples, 'source': source}

        # Generate version
        version = f"v{timezone.now().strftime('%Y%m%d%H%M%S')}"

        report = []
        report.append("=" * 60)
        report.append(f"SPK Training Report - {version}")
        report.append("=" * 60)
        report.append(f"Samples: {n_samples}")
        report.append(f"Source: {source}")
        report.append(f"Method: {method}, Alpha: {alpha}")
        report.append("")
        report.append("Expert weights:")
        for k, v in weights_expert.items():
            report.append(f"  {k}: {v:.6f}")
        report.append("")
        report.append("Data weights:")
        for k, v in weights_data.items():
            report.append(f"  {k}: {v:.6f}")
        report.append("")
        report.append("Final weights (sum={:.6f}):".format(sum(weights_final.values())))
        for k, v in weights_final.items():
            report.append(f"  {k}: {v:.6f}")
        report.append("")
        report.append("Validation:")
        for k, v in validation_metrics.items():
            report.append(f"  {k}: {v}")
        report.append("")
        report.append("Warnings: " + str(warnings))
        report.append("=" * 60)

        self.stdout.write('\n'.join(report))

        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN - not saving'))
            return

        # Build full model report if we have it
        model_report = {}
        try:
            if df is not None and len(df) > 0:
                model_report = mining.train_weights(df, expert_weights=weights_expert, alpha=alpha_override, n_estimators=n_estimators)
        except Exception:
            model_report = {}

        with transaction.atomic():
            param = ParameterSPK.objects.create(
                version=version,
                is_active=activate,
                n_samples=n_samples,
                method=method,
                alpha=alpha,
                weights_data=weights_data,
                weights_expert=weights_expert,
                weights_final=weights_final,
                thresholds=dict(DEFAULT_THRESHOLDS),
                validation_metrics=validation_metrics,
                warnings=warnings,
                config={'criterion_ranges': {}, 'source': source},
                model_name='random_forest' if model_report.get('model') == 'random_forest' else (method if method != 'expert_only' else None),
                model_report=model_report,
            )
            if activate:
                parameters.invalidate_parameters_cache()
                self.stdout.write(self.style.SUCCESS(f'Created and ACTIVATED {version}'))
            else:
                self.stdout.write(self.style.SUCCESS(f'Created {version} (not activated). Use --activate to activate.'))

        return

