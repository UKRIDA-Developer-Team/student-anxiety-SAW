from django.contrib import admin

from .models import (
    AlternativeCriterionValue,
    Alternative,
    AnalysisRun,
    Criterion,
    Project,
    RecommendationGroup,
)


class CriterionInline(admin.TabularInline):
    model = Criterion
    extra = 0
    fields = ("name", "display_name", "type", "weight", "order")


class RecommendationGroupInline(admin.TabularInline):
    model = RecommendationGroup
    extra = 0
    fields = ("name", "threshold")
    filter_horizontal = ()


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("name", "created_at", "updated_at")
    search_fields = ("name",)
    inlines = [CriterionInline, RecommendationGroupInline]


@admin.register(Criterion)
class CriterionAdmin(admin.ModelAdmin):
    list_display = ("name", "project", "type", "weight", "order")
    list_filter = ("project", "type")
    list_editable = ("weight", "order")
    search_fields = ("name", "display_name")


class AlternativeCriterionValueInline(admin.TabularInline):
    model = AlternativeCriterionValue
    extra = 0


@admin.register(Alternative)
class AlternativeAdmin(admin.ModelAdmin):
    list_display = ("label", "project")
    list_filter = ("project",)
    inlines = [AlternativeCriterionValueInline]


@admin.register(RecommendationGroup)
class RecommendationGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "project", "threshold")
    list_filter = ("project",)
    filter_horizontal = ("criteria",)


@admin.register(AnalysisRun)
class AnalysisRunAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "project",
        "source_type",
        "status",
        "started_at",
        "finished_at",
        "created_at",
    )
    list_filter = ("project", "source_type", "status")
    readonly_fields = (
        "config_snapshot",
        "result",
        "started_at",
        "finished_at",
        "created_at",
    )
