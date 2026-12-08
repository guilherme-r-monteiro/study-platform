from collections.abc import Collection

from pydantic import JsonValue

from organon.errors import ErrorCode, Invalid

TOOL_FIELD = "body.tool"


def check_tool_enabled(enabled_tools: Collection[str], body: dict[str, JsonValue]) -> None:
    tool = body.get("tool")
    if not isinstance(tool, str) or tool not in enabled_tools:
        raise Invalid(ErrorCode.ITEM_TYPE_NOT_ENABLED, f"tool {tool} is not enabled for this path", TOOL_FIELD)
