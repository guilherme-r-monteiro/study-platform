from datetime import datetime

from organon.engine.scheduler import CardState, retrievability

RETENTION_DIGITS = 3


def mean_retention(cards: list[CardState], at: datetime) -> float | None:
    reviewed = [card for card in cards if card.reps > 0]
    if not reviewed:
        return None
    return round(sum(retrievability(card, at) for card in reviewed) / len(reviewed), RETENTION_DIGITS)
