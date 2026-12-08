import csv
import re
from pathlib import Path

from organon.errors import ErrorCode, Invalid

SYNONYMS_FILE = Path("files") / "synonyms.csv"
PAIR_SIZE = 2

SynonymPair = tuple[str, str]


def load_pairs(subject_folder: Path) -> list[SynonymPair]:
    path = subject_folder / SYNONYMS_FILE
    if not path.is_file():
        return []
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.reader(handle))
    except UnicodeDecodeError as error:
        raise Invalid(ErrorCode.UNREADABLE_FILE, f"{SYNONYMS_FILE} is not UTF-8 text: {error.reason}", "synonyms") from error
    return [
        (row[0].strip(), row[1].strip())
        for row in rows
        if len(row) >= PAIR_SIZE and row[0].strip() and row[1].strip()
    ]


def _replaced(query: str, term: str, other: str) -> str | None:
    pattern = re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE)
    changed = pattern.sub(lambda _: other, query)
    return changed if changed != query else None


def expand(query: str, pairs: list[SynonymPair]) -> list[str]:
    found: list[str] = []
    for first, second in pairs:
        for term, other in ((first, second), (second, first)):
            changed = _replaced(query, term, other)
            if changed is not None and changed not in found and changed != query:
                found = [*found, changed]
    return found
