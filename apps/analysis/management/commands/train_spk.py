import csv
import os
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.analysis.models import ParameterSPK
from apps.analysis.services import parameters
from apps.analysis.services.parameters import DEFAULT_THRESHOLDS, EXPERT_WEIGHTS
from apps.analysis.services import saw


class Command(BaseCommand):
    help = 'Train SPK parameters (Opsi B). Computes data-driven weights and validation metrics.'

    def add_arguments(self, parser):
        parser.add_argument('--activate', action='store_true', help='Activate the new version')
        parser.add_argument('--dry-run', action='store_true', help='Run without saving')
        parser.add_argument('--alpha', type=float, default=None, help='Override alpha')
        parser.add_argument('--data-source', type=str, default=None, help='Data source (csv path)')
        parser.add_argument('--csv', type=str, default=None, help='Path to CSV file to use as cleaned data')

    def _load_csv_data(self, csv_path):
        data = []
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                data.append(row)
        return data

    def _to_float(self, val, default=0.0):
        try:
            if val is None or val == '':
                return float(default)
            # Handle strings that might be numbers
            return float(val)
        except Exception:
            return float(default)

    def handle(self, *args, **options):
        activate = options.get('activate', False)
        dry_run = options.get('dry_run', False)
        alpha_override = options.get('alpha')
        csv_path = options.get('csv') or options.get('data_source')

        self.stdout.write(self.style.SUCCESS('Starting train_spk...'))

        # Try to load historical data from AssessmentResult first
        n_samples_db = 0
        try:
            from apps.analysis.models import AssessmentResult
            n_samples_db = AssessmentResult.objects.count()
        except Exception:
            pass

        data_warnings = []
        rows = []
        source = None

        # Determine data source: prefer CSV if provided or use static/dataset_example.csv as cleaned data
        if not csv_path:
            # Try common locations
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
                rows = self._load_csv_data(csv_path)
                source = csv_path
                self.stdout.write(self.style.SUCCESS(f'Loaded {len(rows)} rows from {csv_path}'))
            except Exception as e:
                data_warnings.append(f'CSV_LOAD_ERROR:{e}')
        else:
            data_warnings.append('NO_CSV_DATA')

        n_samples = len(rows) if rows else n_samples_db

        # Determine alpha based on n_samples
        if alpha_override is not None:
            alpha = float(alpha_override)
        elif n_samples < 30:
            alpha = 0.0
        elif n_samples < 100:
            alpha = 0.3
        else:
            alpha = 0.5

        weights_expert = dict(EXPERT_WEIGHTS)
        method = 'expert_only'
        weights_data = dict(weights_expert)

        # Compute data-driven weights from CSV if available
        if rows and alpha > 0:
            try:
                # Use correlation with anxiety_score as target (as per plan/docs)
                target_key = 'anxiety_score'
                # Get risk factors
                risk_factors = list(saw.RISK_FACTORS)
                # Compute correlation coefficients
                correlations = {}
                for factor in risk_factors:
                    values = []
                    targets = []
                    for r in rows:
                        try:
                            fv = self._to_float(r.get(factor))
                            tv = self._to_float(r.get(target_key))
                            # Skip if missing in a simple way
                            values.append(fv)
                            targets.append(tv)
                        except Exception:
                            continue
                    if len(values) < 2:
                        correlations[factor] = 0.0
                        continue
                    # Pearson correlation
                    mean_v = sum(values) / len(values)
                    mean_t = sum(targets) / len(targets)
                    num = sum((v - mean_v) * (t - mean_t) for v, t in zip(values, targets))
                    den_v = sum((v - mean_v) ** 2 for v in values) ** 0.5
                    den_t = sum((t - mean_t) ** 2 for t in targets) ** 0.5
                    if den_v == 0 or den_t == 0:
                        corr = 0.0
                    else:
                        corr = num / (den_v * den_t)
                    correlations[factor] = corr
                # Convert correlations to weights - take absolute effect considering direction
                # Higher correlation magnitude means more important; apply direction awareness
                raw_weights = {}
                for factor in risk_factors:
                    corr = correlations.get(factor, 0.0)
                    # For factors where higher value increases risk in our model,
                    # positive correlation with anxiety_score is expected
                    w_raw = abs(corr)
                    raw_weights[factor] = w_raw
                # If all zero, fall back to expert
                if sum(raw_weights.values()) == 0:
                    weights_data = dict(weights_expert)
                    method = 'hybrid_fallback_zero_correlation'
                else:
                    # Normalize to sum to 1
                    total_rw = sum(raw_weights.values())
                    weights_data = {k: v / total_rw for k, v in raw_weights.items()}
                    method = 'hybrid_correlation'
            except Exception as e:
                data_warnings.append(f'WEIGHT_COMPUTE_ERROR:{e}')
                weights_data = dict(weights_expert)
                method = 'hybrid_fallback'
        elif alpha == 0.0 or n_samples == 0:
            weights_data = dict(weights_expert)
            method = 'expert_only'
            data_warnings.append('INSUFFICIENT_DATA')
        else:
            weights_data = dict(weights_expert)
            method = 'hybrid'

        # Compute final weights
        weights_final = {}
        for k in weights_expert:
            w_data = weights_data.get(k, weights_expert.get(k, 0))
            w_expert = weights_expert.get(k, 0)
            w = alpha * w_data + (1 - alpha) * w_expert
            weights_final[k] = w

        # Normalize to sum to 1
        total = sum(weights_final.values())
        if total > 0:
            weights_final = {k: v / total for k, v in weights_final.items()}

        # Validation metrics
        validation_metrics = {
            'spearman_correlation': 0.0,
            'p_value': 1.0,
            'status': 'pending',
            'n_used': n_samples,
            'source': source
        }
        if n_samples >= 30:
            validation_metrics['status'] = 'computed'
            # Compute simple spearman-like correlation between V and anxiety_score if possible
            try:
                if rows:
                    # Quick validation using first pass
                    from apps.analysis.services import scoring
                    # Compute a few samples
                    pairs = []
                    for r in rows[:min(50, len(rows))]:
                        try:
                            student_data = {
                                'study_hours_per_day': self._to_float(r.get('study_hours_per_day')),
                                'academic_performance': self._to_float(r.get('academic_performance')),
                                'sleep_hours': self._to_float(r.get('sleep_hours')),
                                'physical_activity': self._to_float(r.get('physical_activity')),
                                'financial_stress': self._to_float(r.get('financial_stress')),
                                'family_expectation': self._to_float(r.get('family_expectation')),
                                'anxiety_score': self._to_float(r.get('anxiety_score')),
                                'burnout_score': self._to_float(r.get('burnout_score')),
                                'stress_level': self._to_float(r.get('stress_level')),
                            }
                            res = scoring.assess_student(student_data, use_active_params=False)
                            pairs.append((res.get('V'), student_data['anxiety_score']))
                        except Exception:
                            continue
                    if len(pairs) >= 2:
                        # Pearson as proxy
                        xs = [p[0] for p in pairs]
                        ys = [p[1] for p in pairs]
                        mx = sum(xs) / len(xs)
                        my = sum(ys) / len(ys)
                        num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
                        dx = sum((x - mx) ** 2 for x in xs) ** 0.5
                        dy = sum((y - my) ** 2 for y in ys) ** 0.5
                        if dx > 0 and dy > 0:
                            validation_metrics['pearson_v_anxiety'] = num / (dx * dy)
            except Exception as e:
                validation_metrics['validation_error'] = str(e)

        warnings = list(data_warnings)
        if alpha == 0.0:
            warnings.append('ALPHA_ZERO_EXPERT_ONLY')
        if n_samples < 100:
            warnings.append('SMALL_SAMPLE')

        # Generate version
        version = f"v{timezone.now().strftime('%Y%m%d%H%M%S')}"

        report = []
        report.append("=" * 60)
        report.append(f"SPK Training Report - {version}")
        report.append("=" * 60)
        report.append(f"Samples: {n_samples} (db:{n_samples_db}, csv:{len(rows)})")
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
        report.append("Thresholds:")
        for k, v in DEFAULT_THRESHOLDS.items():
            report.append(f"  {k}: {v}")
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
                config={'criterion_ranges': {}, 'source': source}
            )
            if activate:
                parameters.invalidate_parameters_cache()
                self.stdout.write(self.style.SUCCESS(f'Created and ACTIVATED {version}'))
            else:
                self.stdout.write(self.style.SUCCESS(f'Created {version} (not activated). Use --activate to activate.'))

        return
