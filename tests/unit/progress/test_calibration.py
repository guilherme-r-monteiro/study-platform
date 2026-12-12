from datetime import datetime

from organon.progress.calibration import calibration
from organon.progress.queries import AnswerRow


def _rows(confidence: str, ratings: list[int]) -> list[AnswerRow]:
    return [
        AnswerRow(f"{confidence}{n}", "it", "u", datetime.fromisoformat("2026-12-07T09:00:00-03:00"), confidence, rating)
        for n, rating in enumerate(ratings)
    ]


def test_counts_by_confidence() -> None:
    result = calibration(_rows("sure", [3, 3, 4, 3, 1]) + _rows("not_sure", [3, 1]))
    assert (result.sure.answered, result.sure.correct) == (5, 4)
    assert (result.not_sure.answered, result.not_sure.correct) == (2, 1)
