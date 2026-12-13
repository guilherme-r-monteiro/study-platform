import sqlite3
from datetime import date, datetime, time, tzinfo

from pydantic import BaseModel

from organon.progress.calibration import Calibration, calibration
from organon.progress.parts import Part, path_parts
from organon.progress.queries import AnswerRow, UnitCard, answer_rows, path_deadline, unit_cards
from organon.progress.retention import mean_retention
from organon.progress.scores import WeekScore, weekly_scores


class PartProgress(BaseModel):
    part_id: str
    kind: str
    title: str
    weeks: list[WeekScore]
    retention_today: float | None
    retention_deadline: float | None
    calibration: Calibration


class GetProgressOutput(BaseModel):
    parts: list[PartProgress]


def _deadline_start(deadline: date | None, tz: tzinfo | None) -> datetime | None:
    return datetime.combine(deadline, time(0), tzinfo=tz) if deadline else None


def _part_progress(
    part: Part, answers: list[AnswerRow], cards: list[UnitCard], now: datetime, deadline_at: datetime | None
) -> PartProgress:
    in_part = set(part.unit_ids)
    part_answers = [row for row in answers if row.unit_id in in_part]
    part_cards = [entry.card for entry in cards if entry.unit_id in in_part]
    return PartProgress(
        part_id=part.part_id,
        kind=part.kind,
        title=part.title,
        weeks=weekly_scores(part_answers, now.tzinfo),
        retention_today=mean_retention(part_cards, now),
        retention_deadline=mean_retention(part_cards, deadline_at) if deadline_at else None,
        calibration=calibration(part_answers),
    )


def path_progress(conn: sqlite3.Connection, path_id: str, now: datetime) -> GetProgressOutput:
    answers = answer_rows(conn, path_id)
    cards = unit_cards(conn, path_id)
    deadline_at = _deadline_start(path_deadline(conn, path_id), now.tzinfo)
    parts = path_parts(conn, path_id)
    return GetProgressOutput(parts=[_part_progress(part, answers, cards, now, deadline_at) for part in parts])
