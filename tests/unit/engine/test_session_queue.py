from organon.engine.session_queue import QueueEntry, apply_answer

RELEARN_NEW = 3
RELEARN_REVIEW = 1


def _queue(count: int, is_new: bool = True) -> list[QueueEntry]:
    return [QueueEntry(item_id=f"i{index}", unit_id="u", context="review", is_new=is_new) for index in range(count)]


def _answer(queue: list[QueueEntry], item_id: str, correct: bool) -> tuple[list[QueueEntry], bool]:
    return apply_answer(queue, item_id, correct, RELEARN_NEW, RELEARN_REVIEW)


def test_wrong_new_item_needs_three_correct() -> None:
    queue, requeued = _answer(_queue(5), "i0", False)
    flags = [requeued]
    for _ in range(3):
        queue, requeued = _answer(queue, "i0", True)
        flags.append(requeued)
    assert flags == [True, True, True, False]
    assert "i0" not in [entry.item_id for entry in queue]


def test_wrong_reviewed_item_needs_one_correct() -> None:
    queue, requeued = _answer(_queue(5, is_new=False), "i0", False)
    assert requeued
    queue, requeued = _answer(queue, "i0", True)
    assert not requeued
    assert [entry.item_id for entry in queue] == ["i1", "i2", "i3", "i4"]


def test_reinsert_after_three_others() -> None:
    queue, _ = _answer(_queue(6), "i0", False)
    assert [entry.item_id for entry in queue] == ["i1", "i2", "i3", "i0", "i4", "i5"]
    short, _ = _answer(_queue(3), "i0", False)
    assert [entry.item_id for entry in short] == ["i1", "i2", "i0"]


def test_correct_first_answer_leaves_and_does_not_mutate() -> None:
    original = _queue(3)
    queue, requeued = _answer(original, "i1", True)
    assert not requeued
    assert [entry.item_id for entry in queue] == ["i0", "i2"]
    assert [entry.item_id for entry in original] == ["i0", "i1", "i2"]


def test_answer_of_item_not_in_queue_changes_nothing() -> None:
    queue, requeued = _answer(_queue(2), "other", False)
    assert not requeued
    assert [entry.item_id for entry in queue] == ["i0", "i1"]
