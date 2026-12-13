from datetime import timedelta

from organon.planner.fill import fill_days
from organon.planner.model import NewWorkRate, TaskKind
from organon.planner.simulate import predicted_retention
from tests.unit.planner.planner_seed import TODAY, every_day, plan_inputs, reviewed_card


def test_lowest_predicted_retention_first() -> None:
    due = [reviewed_card(f"i{n:02d}", TODAY - timedelta(days=n + 1)) for n in range(30)]
    overdue = [type(card)(card.ref_id, card.kind, card.unit_id, card.card, TODAY, card.item_type) for card in due]
    inputs = plan_inputs(items=overdue, targets=every_day(5, 2), roadmap_days=2)
    available = {TODAY: 5.0, TODAY + timedelta(days=1): 5.0}
    first, second = fill_days(inputs, available, 0.9, NewWorkRate(0, 0))
    kept = [task.ref_id for task in first.tasks]
    recall = {card.ref_id: predicted_retention(card.card, TODAY, None) for card in overdue}
    ranked = sorted(recall, key=lambda ref: (recall[ref], ref))
    assert kept == ranked[:15]
    assert first.planned_minutes <= 5.0 + 1e-9
    moved = [task for task in second.tasks if task.task_kind == TaskKind.ITEM_REVIEW]
    assert moved and all(task.reason["moved_from"] == TODAY.isoformat() for task in moved)
    assert {task.ref_id for task in moved} <= set(ranked[15:])
