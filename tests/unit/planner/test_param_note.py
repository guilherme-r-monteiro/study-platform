from organon.planner.param_note import param_note


def test_note_only_without_optimizer_and_enough_reviews() -> None:
    note = param_note(1000, 1000, False)
    assert note is not None
    assert note.reason == "optimizer_not_installed"
    assert note.review_count == 1000
    assert "[optimizer]" in note.install_command
    assert param_note(1000, 1000, True) is None
    assert param_note(999, 1000, False) is None
    assert param_note(999, 1000, True) is None
