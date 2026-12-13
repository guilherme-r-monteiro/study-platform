import math
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import UTC, date, timedelta
from itertools import groupby

from pydantic import JsonValue

from organon.engine.scheduler import CardState
from organon.planner.estimates import new_items_minutes, unit_minutes, unit_source
from organon.planner.model import (
    SECONDS_PER_MINUTE,
    SOURCE_FIRST_INPUT,
    SOURCE_UNIT_RECALL,
    NewItem,
    NewUnit,
    NewWorkRate,
    PlanDay,
    PlanInputs,
    PlannedCard,
    PlannedTask,
    TaskKind,
)
from organon.planner.simulate import (
    PASS_RATING,
    card_seconds,
    next_state,
    predicted_retention,
)

FUZZ_RANGES = ((2.5, 7.0, 0.15), (7.0, 20.0, 0.1), (20.0, math.inf, 0.05))
MIN_FUZZ_INTERVAL = 2.5
MIN_FUZZED_DAYS = 2
RETENTION_DIGITS = 3
EPSILON = 1e-9
KIND_ORDER = (TaskKind.ITEM_REVIEW, TaskKind.UNIT_RECALL)


@dataclass(frozen=True)
class Pending:
    card: PlannedCard
    minutes: float
    moved_from: date | None = None
    fuzz: tuple[date, date] | None = None


@dataclass(frozen=True)
class DayState:
    tasks: list[PlannedTask]
    room: float


def fuzz_range(interval_days: int) -> tuple[int, int]:
    if interval_days < MIN_FUZZ_INTERVAL:
        return interval_days, interval_days
    delta = 1.0 + sum(
        factor * max(min(interval_days, end) - start, 0.0)
        for start, end, factor in FUZZ_RANGES
    )
    high = round(interval_days + delta)
    return min(max(MIN_FUZZED_DAYS, round(interval_days - delta)), high), high


def _ratio(planned: float, available: float) -> float:
    return planned / available if available > 0 else math.inf


def least_loaded_day(
    candidates: list[date], load: dict[date, float], available: dict[date, float]
) -> date:
    return min(
        candidates,
        key=lambda day: (_ratio(load.get(day, 0.0), available.get(day, 0.0)), day),
    )


class _Planner:
    def __init__(
        self, inputs: PlanInputs, available: dict[date, float], retention: float
    ) -> None:
        self.inputs = inputs
        self.available = available
        self.retention = retention
        self.days = [
            inputs.today + timedelta(days=offset)
            for offset in range(inputs.roadmap_days)
        ]
        self.pending: defaultdict[date, list[Pending]] = defaultdict(list)
        self.load: defaultdict[date, float] = defaultdict(float)

    def add(self, entry: Pending, day: date) -> None:
        self.pending[day].append(entry)
        self.load[day] += entry.minutes

    def seed(self) -> None:
        for card in self.inputs.cards:
            day = max(card.due, self.inputs.today)
            if day <= self.days[-1]:
                self.add(
                    Pending(
                        card,
                        card_seconds(card, self.inputs.estimates) / SECONDS_PER_MINUTE,
                    ),
                    day,
                )

    def place(self, card: PlannedCard, state: CardState, day: date) -> None:
        low, high = fuzz_range((state.due.astimezone(UTC).date() - day).days)
        candidates = [
            day + timedelta(days=offset)
            for offset in range(max(low, 1), max(high, 1) + 1)
        ]
        inside = [candidate for candidate in candidates if candidate <= self.days[-1]]
        if not inside:
            return
        target = least_loaded_day(inside, self.load, self.available)
        moved = replace(card, card=state, due=target)
        fuzz = (candidates[0], candidates[-1]) if len(candidates) > 1 else None
        self.add(
            Pending(
                moved,
                card_seconds(moved, self.inputs.estimates) / SECONDS_PER_MINUTE,
                fuzz=fuzz,
            ),
            target,
        )

    def review_next(self, card: PlannedCard, day: date) -> None:
        state = next_state(
            card.card,
            PASS_RATING,
            day,
            self.retention,
            self.inputs.deadline,
            self.inputs.parameters,
        )
        self.place(card, state, day)


def _recall_of(entry: Pending, day: date, inputs: PlanInputs) -> float:
    return predicted_retention(entry.card.card, day, inputs.parameters)


def fit_due(
    entries: list[Pending], day: date, room: float, inputs: PlanInputs
) -> tuple[list[Pending], list[Pending]]:
    ranked = sorted(
        entries, key=lambda entry: (_recall_of(entry, day, inputs), entry.card.ref_id)
    )
    if sum(entry.minutes for entry in entries) <= room + EPSILON:
        kept, moved = ranked, []
    else:
        cumulative = 0.0
        count = 0
        for entry in ranked:
            if cumulative + entry.minutes > room + EPSILON:
                break
            cumulative += entry.minutes
            count += 1
        kept, moved = ranked[:count], ranked[count:]
    return sorted(kept, key=lambda entry: KIND_ORDER.index(entry.card.kind)), moved


def _review_reason(
    entry: Pending, day: date, inputs: PlanInputs
) -> dict[str, JsonValue]:
    card = entry.card
    estimates = inputs.estimates
    is_item = card.kind == TaskKind.ITEM_REVIEW
    source = (
        estimates.review_source(card.item_type)
        if is_item
        else estimates.sources[SOURCE_UNIT_RECALL]
    )
    reason: dict[str, JsonValue] = {
        "estimate_source": source.value,
        "estimate_minutes": entry.minutes,
        "predicted_retention": round(_recall_of(entry, day, inputs), RETENTION_DIGITS),
    }
    if is_item:
        reason |= {"due": card.due.isoformat(), "item_type": card.item_type}
    if entry.moved_from is not None:
        reason["moved_from"] = entry.moved_from.isoformat()
    if entry.fuzz is not None:
        reason["fuzz_range"] = [entry.fuzz[0].isoformat(), entry.fuzz[1].isoformat()]
    return reason


def _review_task(entry: Pending, day: date, inputs: PlanInputs) -> PlannedTask:
    card = entry.card
    return PlannedTask(
        card.kind,
        card.ref_id,
        card.unit_id,
        entry.minutes,
        _review_reason(entry, day, inputs),
    )


def _new_items_tasks(items: list[NewItem], inputs: PlanInputs) -> list[PlannedTask]:
    estimates = inputs.estimates
    each = new_items_minutes(1, estimates)
    source = estimates.sources[SOURCE_FIRST_INPUT].value
    return [
        PlannedTask(
            TaskKind.NEW_ITEMS,
            unit_id,
            unit_id,
            each * len(group),
            {"estimate_source": source, "estimate_minutes": each, "items": len(group)},
        )
        for unit_id, group in (
            (unit_id, list(members))
            for unit_id, members in groupby(items, key=lambda i: i.unit_id)
        )
    ]


def _taken_items(
    queue: list[NewItem], rate: NewWorkRate, room: float, inputs: PlanInputs
) -> list[NewItem]:
    each = new_items_minutes(1, inputs.estimates)
    fitting = math.floor((room + EPSILON) / each) if each > 0 else len(queue)
    return queue[: max(min(rate.items, fitting), 0)]


def _taken_units(
    queue: list[NewUnit], rate: NewWorkRate, room: float, inputs: PlanInputs
) -> list[NewUnit]:
    taken: list[NewUnit] = []
    for unit in queue[: rate.units]:
        minutes = unit_minutes(unit, inputs.estimates)
        if minutes > room + EPSILON:
            break
        taken.append(unit)
        room -= minutes
    return taken


def _unit_task(unit: NewUnit, inputs: PlanInputs) -> PlannedTask:
    minutes = unit_minutes(unit, inputs.estimates)
    source = unit_source(unit, inputs.estimates).value
    reason: dict[str, JsonValue] = {
        "estimate_source": source,
        "estimate_minutes": minutes,
    }
    return PlannedTask(TaskKind.NEW_UNIT, unit.unit_id, unit.unit_id, minutes, reason)


def _new_item_card(item: NewItem, day: date) -> PlannedCard:
    return PlannedCard(
        item.item_id, TaskKind.ITEM_REVIEW, item.unit_id, None, day, item.item_type
    )


def fill_days(
    inputs: PlanInputs,
    available: dict[date, float],
    retention: float,
    rate: NewWorkRate,
) -> list[PlanDay]:
    planner = _Planner(inputs, available, retention)
    planner.seed()
    item_queue = list(inputs.new_items)
    unit_queue = list(inputs.new_units)
    backlog: list[Pending] = []
    plan: list[PlanDay] = []
    for day in planner.days:
        room = available.get(day, 0.0)
        kept, moved = fit_due(backlog + planner.pending[day], day, room, inputs)
        backlog = [
            replace(entry, moved_from=entry.moved_from or day) for entry in moved
        ]
        tasks = [_review_task(entry, day, inputs) for entry in kept]
        for entry in kept:
            planner.review_next(entry.card, day)
        room -= sum(entry.minutes for entry in kept)
        items = _taken_items(item_queue, rate, room, inputs)
        item_queue = item_queue[len(items) :]
        tasks += _new_items_tasks(items, inputs)
        room -= new_items_minutes(len(items), inputs.estimates)
        for item in items:
            planner.review_next(_new_item_card(item, day), day)
        units = _taken_units(unit_queue, rate, room, inputs)
        unit_queue = unit_queue[len(units) :]
        tasks += [_unit_task(unit, inputs) for unit in units]
        plan.append(
            PlanDay(
                day, available.get(day, 0.0), sum(task.minutes for task in tasks), tasks
            )
        )
    return plan
