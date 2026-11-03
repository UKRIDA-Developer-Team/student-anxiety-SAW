from rest_framework import serializers

from .models import AnalysisRun


class AnalysisRunCreateSerializer(serializers.Serializer):
    """Validates the body of POST .../projects/{id}/analysis/run/."""

    source_type = serializers.ChoiceField(choices=AnalysisRun.SourceType.choices)

    # Dataset-based method: rows are supplied already validated/cleaned
    # by the caller (e.g. a Data Mining app) — this app does not fetch
    # or re-clean them itself.
    dataset_rows = serializers.ListField(
        child=serializers.DictField(), required=False
    )
    dataset_reference = serializers.JSONField(required=False)

    # User-defined method: existing Alternative rows under the project.
    alternative_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False
    )

    # Optional overrides.
    criteria_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False
    )
    recommendation_threshold = serializers.FloatField(required=False)

    def validate(self, attrs):
        source_type = attrs["source_type"]
        if source_type == AnalysisRun.SourceType.DATASET and not attrs.get(
            "dataset_rows"
        ):
            raise serializers.ValidationError(
                {"dataset_rows": "Required when source_type='dataset'."}
            )
        if source_type == AnalysisRun.SourceType.MANUAL and not attrs.get(
            "alternative_ids"
        ):
            raise serializers.ValidationError(
                {"alternative_ids": "Required when source_type='manual'."}
            )
        return attrs


class AnalysisRunSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnalysisRun
        fields = [
            "id",
            "project",
            "status",
            "config_snapshot",
            "started_at",
            "finished_at",
        ]
        read_only_fields = fields


class AnalysisRunResultsSerializer(serializers.Serializer):
    """Response shape of GET .../analysis/runs/{id}/results/.

    Exists mainly so the endpoint appears in `/api/schema/` with the real
    payload shape instead of being dropped (RetrieveAPIView has no default
    serializer for the custom `retrieve` override).
    """

    run_id = serializers.UUIDField()
    generated_at = serializers.DateTimeField()
    ranking = serializers.ListField(child=serializers.DictField())
