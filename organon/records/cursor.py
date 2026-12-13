import base64
import json

from organon.errors import ErrorCode, Invalid

CURSOR_FIELD = "cursor"


def encode(at: str, row_id: str) -> str:
    raw = json.dumps([at, row_id]).encode()
    return base64.urlsafe_b64encode(raw).decode()


def decode(cursor: str) -> tuple[str, str]:
    try:
        at, row_id = json.loads(base64.urlsafe_b64decode(cursor.encode()))
        if isinstance(at, str) and isinstance(row_id, str):
            return at, row_id
    except ValueError:
        pass
    raise Invalid(ErrorCode.SCHEMA_VIOLATION, "the cursor is not valid", CURSOR_FIELD)
