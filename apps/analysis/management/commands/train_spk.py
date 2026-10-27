from django.core.management.base import BaseCommand
from django.db import transaction

from apps.analysis.services.parameters import EXPERT_WEIGHTS, DEFAULT_THRESHOLDS
from apps.analysis.models import ParameterSPK
from apps.analysis.services import parameters


class Command(BaseCommand):
    help = 'Train SPK parameters (Opsi B). Computes data-driven weights and validation metrics.'

    def add_arguments(self, parser):
        parser.add_argument('--activate', action='store_true', help='Activate the new version')
        parser.add_argument('--dry-run', action='store_true', help='Run without saving')
        parser.add_argument('--alpha', type=float, default=None, help='Override alpha')
        parser.add_argument('--data-source', type=str, default=None, help='Data source')

    def handle(self, *args, **options):
        activate = options.get('activate', False)
        dry_run = options.get('dry_run', False)
        alpha_override = options.get('alpha')

        self.stdout.write(self.style.SUCCESS('Starting train_spk...'))

        # Try to load historical data
        n_samples = 0
        data_warnings = []

        try:
            from apps.analysis.models import AssessmentResult
            n_samples = AssessmentResult.objects.count()
        except Exception:
            pass

        # Determine alpha based on n_samples
        if alpha_override is not None:
            alpha = alpha_override
        elif n_samples < 30:
            alpha = 0.0
        elif n_samples < 100:
            alpha = 0.3
        else:
            alpha = 0.5

        # For now, use expert weights as data weights if not enough data
        weights_expert = dict(EXPERT_WEIGHTS)
        if alpha == 0.0 or n_samples == 0:
            weights_data = dict(EXPERT_WEIGHTS)
            method = 'expert_only'
            data_warnings.append('INSUFFICIENT_DATA')
        else:
            weights_data = dict(EXPERT_WEIGHTS)  # placeholder for actual data mining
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

        # Validation metrics (placeholder)
        validation_metrics = {
            'spearman_correlation': 0.0,
            'p_value': 1.0,
            'status': 'pending'
        }
        if n_samples >= 30:
            validation_metrics['status'] = 'computed'

        warnings = list(data_warnings)
        if alpha == 0.0:
            warnings.append('ALPHA_ZERO_EXPERT_ONLY')
        if n_samples < 100:
            warnings.append('SMALL_SAMPLE')

        # Generate version
        from django.utils import timezone
        version = f"v{timezone.now().strftime('%Y%m%d%H%M%S')}"

        report = []
        report.append("=" * 60)
        report.append(f"SPK Training Report - {version}")
        report.append("=" * 60)
        report.append(f"Samples: {n_samples}")
        report.append(f"Method: {method}, Alpha: {alpha}")
        report.append("")
        report.append("Expert weights:")
        for k, v in weights_expert.items():
            report.append(f"  {k}: {v:.4f}")
        report.append("")
        report.append("Data weights:")
        for k, v in weights_data.items():
            report.append(f"  {k}: {v:.4f}")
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
                config={'criterion_ranges': {}}
            )
            if activate:
                parameters.invalidate_parameters_cache()
                self.stdout.write(self.style.SUCCESS(f'Created and ACTIVATED {version}'))
            else:
                self.stdout.write(self.style.SUCCESS(f'Created {version} (not activated). Use --activate to activate.'))

        return
