import pytest

from organon.errors import Invalid
from organon.records.cursor import decode, encode


def test_round_trip() -> None:
    assert decode(encode("2026-12-07T08:00:00-03:00", "in-1")) == ("2026-12-07T08:00:00-03:00", "in-1")


def test_a_text_that_is_not_a_cursor_is_invalid() -> None:
    with pytest.raises(Invalid):
        decode("not a cursor")
