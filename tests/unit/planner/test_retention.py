from datetime import timedelta

from organon.planner.retention import choose_retention, mean_review_minutes
from tests.unit.planner.planner_seed import TODAY, cards, plan_inputs


def test_highest_retention_that_fits() -> None:
    inputs = plan_inputs(items=cards(200))
    budget = (mean_review_minutes(inputs, 0.88) + mean_review_minutes(inputs, 0.89)) / 2
    available = {TODAY + timedelta(days=offset): budget for offset in range(60)}
    choice = choose_retention(inputs, available, 0.0)
    assert choice.retention == 0.88
    assert choice.extra_minutes_next_retention is not None
    assert choice.extra_minutes_next_retention > 0


def test_learner_value_wins() -> None:
    inputs = plan_inputs(items=cards(10), retention_set_by_learner=0.93)
    available = {TODAY + timedelta(days=offset): 0.0 for offset in range(60)}
    assert choose_retention(inputs, available, 0.0).retention == 0.93
