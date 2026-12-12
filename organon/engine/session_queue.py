from pydantic import BaseModel, ConfigDict, JsonValue

from organon.engine.session_builder import SessionEntry

REINSERT_AFTER = 3


class QueueEntry(BaseModel):
    model_config = ConfigDict(frozen=True)

    item_id: str
    unit_id: str
    context: str
    is_new: bool
    needs: int = 0
    variant: dict[str, JsonValue] | None = None


def from_entries(entries: list[SessionEntry]) -> list[QueueEntry]:
    return [
        QueueEntry(item_id=entry.item_id, unit_id=entry.unit_id, context=entry.context, is_new=entry.is_new)
        for entry in entries
    ]


def apply_answer(
    queue: list[QueueEntry], item_id: str, correct: bool, relearn_new: int, relearn_review: int
) -> tuple[list[QueueEntry], bool]:
    current = next((entry for entry in queue if entry.item_id == item_id), None)
    if current is None:
        return list(queue), False
    needs = _needs_after(current, correct, relearn_new, relearn_review)
    others = [entry for entry in queue if entry.item_id != item_id]
    if needs <= 0:
        return others, False
    position = min(REINSERT_AFTER, len(others))
    return [*others[:position], current.model_copy(update={"needs": needs}), *others[position:]], True


def _needs_after(entry: QueueEntry, correct: bool, relearn_new: int, relearn_review: int) -> int:
    if not correct:
        return relearn_new if entry.is_new else relearn_review
    return entry.needs - 1 if entry.needs > 0 else 0
