from rest_framework import serializers

from apps.analysis.models import Alternative, AlternativeCriterionValue, Criterion, Project


class ProjectSerializer(serializers.ModelSerializer):
    criteria_count = serializers.IntegerField(source="criteria.count", read_only=True)
    alternatives_count = serializers.IntegerField(source="alternatives.count", read_only=True)
    # ID pemilik sebagai string agar konsisten dengan field ID (UUID) lain di API.
    owner = serializers.CharField(source="owner.pk", read_only=True)

    class Meta:
        model = Project
        fields = [
            "id",
            "name",
            "description",
            "owner",
            "created_at",
            "updated_at",
            "criteria_count",
            "alternatives_count",
        ]
        read_only_fields = [
            "id",
            "owner",
            "created_at",
            "updated_at",
            "criteria_count",
            "alternatives_count",
        ]


class CriterionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Criterion
        fields = ["id", "project", "name", "type", "weight", "order"]
        read_only_fields = ["id", "project"]


class AlternativeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Alternative
        fields = ["id", "project", "label", "external_ref", "created_at"]
        read_only_fields = ["id", "project", "created_at"]


class CriterionValueSerializer(serializers.ModelSerializer):
    raw_value = serializers.FloatField(source="value")
    source = serializers.ChoiceField(choices=["manual", "import"], default="manual")

    class Meta:
        model = AlternativeCriterionValue
        fields = ["id", "alternative", "criterion", "raw_value", "source"]
        read_only_fields = ["id"]

    def validate(self, attrs):
        alternative = attrs["alternative"]
        criterion = attrs["criterion"]
        if alternative.project_id != criterion.project_id:
            raise serializers.ValidationError(
                "The alternative and criterion must belong to the same project."
            )
        return attrs
