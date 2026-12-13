from dataclasses import dataclass
from statistics import median

from organon.planner.model import (
    SECONDS_PER_MINUTE,
    SOURCE_FIRST_INPUT,
    SOURCE_ITEM_REVIEW,
    SOURCE_READING,
    SOURCE_UNIT_RECALL,
    EstimateSource,
    Estimates,
    NewUnit,
)


@dataclass(frozen=True)
class EstimateDefaults:
    review_s: float = 20.0
    recall_min: float = 5.0
    words_per_minute: float = 200.0
    first_input_s: float = 40.0


def _median_or(values: list[float], default: float) -> tuple[float, EstimateSource]:
    if not values:
        return default, EstimateSource.DEFAULT
    return float(median(values)), EstimateSource.MEASURED


def estimate_tasks(
    review_seconds_by_type: dict[str, list[float]],
    recall_minutes_last3: list[float],
    reading_wpm_samples: list[float],
    first_input_seconds: list[float],
    defaults: EstimateDefaults = EstimateDefaults(),
) -> Estimates:
    by_type = {
        name: _median_or(values, defaults.review_s)
        for name, values in review_seconds_by_type.items()
        if values
    }
    pooled = [value for values in review_seconds_by_type.values() for value in values]
    fallback, fallback_source = _median_or(pooled, defaults.review_s)
    recall, recall_source = _median_or(recall_minutes_last3, defaults.recall_min)
    wpm, wpm_source = _median_or(reading_wpm_samples, defaults.words_per_minute)
    first, first_source = _median_or(first_input_seconds, defaults.first_input_s)
    sources = {name: source for name, (_value, source) in by_type.items()} | {
        SOURCE_ITEM_REVIEW: fallback_source,
        SOURCE_UNIT_RECALL: recall_source,
        SOURCE_READING: wpm_source,
        SOURCE_FIRST_INPUT: first_source,
    }
    return Estimates(
        review_s={name: value for name, (value, _source) in by_type.items()},
        recall_min=recall,
        words_per_minute=wpm,
        first_input_s=first,
        sources=sources,
        fallback_review_s=fallback,
    )


def unit_minutes(unit: NewUnit, estimates: Estimates) -> float:
    if unit.seconds:
        return unit.seconds / SECONDS_PER_MINUTE
    return unit.words / estimates.words_per_minute


def unit_source(unit: NewUnit, estimates: Estimates) -> EstimateSource:
    return (
        EstimateSource.MEASURED if unit.seconds else estimates.sources[SOURCE_READING]
    )


def new_items_minutes(count: int, estimates: Estimates) -> float:
    return count * estimates.first_input_s / SECONDS_PER_MINUTE
