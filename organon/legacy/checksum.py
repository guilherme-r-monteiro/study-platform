import hashlib
import json
from collections.abc import Iterable, Mapping

Row = Mapping[str, object]


def _encode(value: object) -> object:
    if isinstance(value, bytes):
        return {"hex": value.hex()}
    raise TypeError(f"value of type {type(value).__name__} has no canonical form")


def canonical_json(rows: Iterable[Row], key: str) -> str:
    ordered = sorted((dict(row) for row in rows), key=lambda row: str(row[key]))
    return json.dumps(
        ordered,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=_encode,
    )


def rows_checksum(rows: Iterable[Row], key: str) -> str:
    return hashlib.sha256(canonical_json(rows, key).encode("utf-8")).hexdigest()
