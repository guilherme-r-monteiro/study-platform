from organon.planner.estimates import EstimateDefaults, estimate_tasks
from organon.planner.model import EstimateSource


def test_defaults_before_data() -> None:
    estimates = estimate_tasks({}, [], [], [], EstimateDefaults())
    assert estimates.review_seconds("flashcard@1") == 20.0
    assert estimates.recall_min == 5.0
    assert estimates.words_per_minute == 200.0
    assert estimates.first_input_s == 40.0
    assert set(estimates.sources.values()) == {EstimateSource.DEFAULT}
    assert estimates.review_source("flashcard@1") == EstimateSource.DEFAULT


def test_median_of_measured_values() -> None:
    estimates = estimate_tasks({"flashcard@1": [10, 30, 12]}, [], [], [], EstimateDefaults())
    assert estimates.review_seconds("flashcard@1") == 12.0
    assert estimates.review_source("flashcard@1") == EstimateSource.MEASURED
