import pytest

from organon.errors import ErrorCode, Invalid
from organon.items.tool_task_rules import check_tool_enabled

BODY = {"prompt": "Light the LED.", "tool": "circuit-board@1", "start_state": {"parts": [], "wires": []}}


def test_tool_not_enabled() -> None:
    with pytest.raises(Invalid) as caught:
        check_tool_enabled([], BODY)
    assert (caught.value.code, caught.value.field, caught.value.status) == (ErrorCode.ITEM_TYPE_NOT_ENABLED, "body.tool", 422)


def test_other_tool_enabled_is_not_enough() -> None:
    with pytest.raises(Invalid):
        check_tool_enabled(["circuit-board@2", "oscilloscope@1"], BODY)


def test_enabled_tool_passes() -> None:
    check_tool_enabled(["circuit-board@1"], BODY)
