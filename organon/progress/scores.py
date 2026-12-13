from collections import Counter
from datetime import tzinfo

from pydantic import BaseModel

from organon.progress.queries import AnswerRow

CORRECT_RATING = 3
SCORE_DIGITS = 3


class WeekScore(BaseModel):
    week: str
    answered: int
    correct: int
    score: float


def weekly_scores(rows: list[AnswerRow], tz: tzinfo) -> list[WeekScore]:
    answered: Counter[str] = Counter()
    correct: Counter[str] = Counter()
    for row in rows:
        week = _week_label(row, tz)
        answered[week] += 1
        correct[week] += row.rating >= CORRECT_RATING
    return [
        WeekScore(week=week, answered=answered[week], correct=correct[week], score=round(correct[week] / answered[week], SCORE_DIGITS))
        for week in sorted(answered)
    ]


def _week_label(row: AnswerRow, tz: tzinfo) -> str:
    year, week, _ = row.started_at.astimezone(tz).date().isocalendar()
    return f"{year}-W{week:02d}"
