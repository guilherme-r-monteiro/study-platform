from dataclasses import dataclass
from datetime import date
from typing import Final

NO_TARGET_MINUTES: Final = 0


@dataclass(frozen=True)
class TimeTargetRow:
    valid_from: date
    weekday: int
    minutes: int


def target_minutes(rows: list[TimeTargetRow], day: date) -> int:
    valid = [row for row in rows if row.valid_from <= day and row.weekday == day.weekday()]
    if not valid:
        return NO_TARGET_MINUTES
    return max(valid, key=lambda row: row.valid_from).minutes
