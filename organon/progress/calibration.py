from pydantic import BaseModel

from organon.progress.queries import AnswerRow
from organon.progress.scores import CORRECT_RATING


class ConfidenceCount(BaseModel):
    answered: int = 0
    correct: int = 0


class Calibration(BaseModel):
    sure: ConfidenceCount
    not_sure: ConfidenceCount


def calibration(rows: list[AnswerRow]) -> Calibration:
    return Calibration(sure=_count(rows, "sure"), not_sure=_count(rows, "not_sure"))


def _count(rows: list[AnswerRow], confidence: str) -> ConfidenceCount:
    chosen = [row for row in rows if row.confidence == confidence]
    return ConfidenceCount(answered=len(chosen), correct=sum(row.rating >= CORRECT_RATING for row in chosen))
