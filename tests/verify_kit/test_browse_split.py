import sys

from tests.verify_kit.conftest import KIT_DIR

sys.path.insert(0, str(KIT_DIR))

from browse import split_at_first_outside  # noqa: E402

FRAME_SELECTOR = "iframe[data-testid=item-frame] >> internal:control=enter-frame >> .cm-content"


def test_fill_value_keeps_the_frame_engine_in_the_selector() -> None:
    assert split_at_first_outside(f"{FRAME_SELECTOR}=def total(xs): return sum(xs)", "fill") == (FRAME_SELECTOR, "def total(xs): return sum(xs)")


def test_fill_value_splits_at_the_first_equals_outside_brackets() -> None:
    assert split_at_first_outside("[data-testid=a]=x=y", "fill") == ("[data-testid=a]", "x=y")
