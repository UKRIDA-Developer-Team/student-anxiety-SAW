from apps.analysis.services import insights


def test_compute_urgency_levels_buckets_into_tertiles():
    ranking = [{"final_score": s} for s in [0.1, 0.2, 0.3, 0.7, 0.8, 0.9]]
    result = insights.compute_urgency_levels(ranking)
    levels = [row["urgency_level"] for row in result]
    # 6 evenly-spread scores split into equal tertiles: 2 low / 2 mid / 2 high.
    assert levels == ["Rendah", "Rendah", "Sedang", "Sedang", "Tinggi", "Tinggi"]


def test_compute_urgency_levels_falls_back_when_too_few_distinct_scores():
    ranking = [{"final_score": 0.5}, {"final_score": 0.5}]
    result = insights.compute_urgency_levels(ranking)
    assert all(row["urgency_level"] in ("Rendah", "Tinggi") for row in result)


class _FakeCriterion:
    def __init__(self, name):
        self.name = name


def test_compute_recommendations_picks_groups_over_threshold():
    normalized = {"sleep_hours": 0.9, "physical_activity": 0.2, "anxiety_score": 0.8}
    groups = [
        _FakeGroupWrapper("Tidur", ["sleep_hours"]),
        _FakeGroupWrapper("Olahraga", ["physical_activity"]),
        _FakeGroupWrapper("Konseling", ["anxiety_score"]),
    ]
    picked = insights.compute_recommendations(normalized, groups, default_threshold=0.6)
    names = [p["group"] for p in picked]
    assert "Tidur" in names
    assert "Konseling" in names
    assert "Olahraga" not in names


def test_compute_recommendations_always_returns_at_least_one():
    normalized = {"x": 0.1}
    groups = [_FakeGroupWrapper("Only", ["x"], threshold=0.9)]
    picked = insights.compute_recommendations(normalized, groups, default_threshold=0.9)
    assert len(picked) == 1
    assert picked[0]["group"] == "Only"


def test_compute_recommendations_caps_at_top_n():
    normalized = {f"c{i}": 0.9 for i in range(10)}
    groups = [_FakeGroupWrapper(f"g{i}", [f"c{i}"], threshold=0.1) for i in range(10)]
    picked = insights.compute_recommendations(
        normalized, groups, default_threshold=0.1, top_n=5
    )
    assert len(picked) == 5


class _FakeGroupWrapper:
    """Mimics a RecommendationGroup: .criteria.all() and .name/.threshold."""

    def __init__(self, name, criterion_names, threshold=0.6):
        self.name = name
        self.threshold = threshold
        self.criteria = _FakeM2M(criterion_names)


class _FakeM2M:
    def __init__(self, names):
        self._names = names

    def all(self):
        return [_FakeCriterion(n) for n in self._names]
