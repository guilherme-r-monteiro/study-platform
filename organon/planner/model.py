from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum

from pydantic import JsonValue

from organon.engine.scheduler import CardState

HORIZON_DAYS = 60
ROADMAP_DAYS = 14
SECONDS_PER_MINUTE = 60.0
SOURCE_ITEM_REVIEW = "item_review"
SOURCE_UNIT_RECALL = "unit_recall"
SOURCE_READING = "new_unit"
SOURCE_FIRST_INPUT = "new_items"


class TaskKind(StrEnum):
    ITEM_REVIEW = "item_review"
    UNIT_RECALL = "unit_recall"
    NEW_UNIT = "new_unit"
    NEW_ITEMS = "new_items"
    PRACTICE_TASK = "practice_task"


class EstimateSource(StrEnum):
    DEFAULT = "default"
    MEASURED = "measured"


@dataclass(frozen=True)
class Estimates:
    review_s: dict[str, float]
    recall_min: float
    words_per_minute: float
    first_input_s: float
    sources: dict[str, EstimateSource]
    fallback_review_s: float

    def review_seconds(self, item_type: str | None) -> float:
        return self.review_s.get(item_type or "", self.fallback_review_s)

    def review_source(self, item_type: str | None) -> EstimateSource:
        return self.sources.get(item_type or "", self.sources[SOURCE_ITEM_REVIEW])


@dataclass(frozen=True)
class PlannedCard:
    ref_id: str
    kind: TaskKind
    unit_id: str
    card: CardState | None
    due: date
    item_type: str | None = None


@dataclass(frozen=True)
class NewUnit:
    unit_id: str
    words: int
    seconds: float | None
    items: int


@dataclass(frozen=True)
class NewItem:
    item_id: str
    unit_id: str
    item_type: str | None = None


@dataclass(frozen=True)
class NewWorkRate:
    units: int
    items: int


@dataclass(frozen=True, kw_only=True)
class PlanInputs:
    today: date
    horizon_days: int = HORIZON_DAYS
    roadmap_days: int = ROADMAP_DAYS
    targets: dict[date, int]
    actual_minutes_14d: list[float]
    items: list[PlannedCard]
    units: list[PlannedCard]
    new_units: list[NewUnit]
    new_items: list[NewItem]
    deadline: date | None
    retention_set_by_learner: float | None
    estimates: Estimates
    parameters: tuple[float, ...] | None = None

    @property
    def cards(self) -> list[PlannedCard]:
        return self.items + self.units


@dataclass(frozen=True)
class PlannedTask:
    task_kind: TaskKind
    ref_id: str
    unit_id: str
    minutes: float
    reason: dict[str, JsonValue] = field(default_factory=dict)


@dataclass(frozen=True)
class PlanDay:
    day: date
    available_minutes: float
    planned_minutes: float
    tasks: list[PlannedTask]


@dataclass(frozen=True)
class RetentionChoice:
    retention: float
    extra_minutes_next_retention: float | None


@dataclass(frozen=True)
class DeadlineInfo:
    date: date
    need_minutes: float
    actual_mean_minutes: float
    warning: bool


@dataclass(frozen=True)
class ParamNote:
    reason: str
    review_count: int
    install_command: str


@dataclass(frozen=True)
class Roadmap:
    retention: float
    extra_minutes_next_retention: float | None
    days: list[PlanDay]
    deadline: DeadlineInfo | None
    param_note: ParamNote | None
