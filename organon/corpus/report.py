import statistics
from collections import Counter
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, JsonValue

from organon.corpus.structure import (
    IngestLine,
    IngestWarning,
    Node,
    PassageLine,
    StructureOrigin,
    UnitTree,
)

PAGE_WITHOUT_TEXT = "page_without_text"
FORMULA_FAILED = "formula_failed"
PAGE_FIELD = "page"


class RunState(StrEnum):
    DONE = "done"
    FAILED = "failed"


class SizeSpread(BaseModel):
    min: float
    median: float
    max: float


class FormulaFailure(BaseModel):
    page: int | None
    message: str


class ReportWarning(BaseModel):
    code: str
    message: str
    locator: dict[str, JsonValue] | None


class ReportError(BaseModel):
    code: str
    message: str


class IngestReport(BaseModel):
    source_id: str
    ingestor: str | None
    ingestor_version: str | None
    started_at: str
    ended_at: str
    state: RunState
    structure_origin: StructureOrigin | None
    units_per_level: list[int]
    leaf_count: int
    leaf_words: SizeSpread
    leaf_seconds: SizeSpread | None
    pages_without_text: list[int]
    pages_with_ocr: list[int]
    formulas_failed: list[FormulaFailure]
    warnings: list[ReportWarning]
    error: ReportError | None


def _spread(values: list[float]) -> SizeSpread:
    if not values:
        return SizeSpread(min=0, median=0, max=0)
    return SizeSpread(
        min=min(values), median=statistics.median(values), max=max(values)
    )


def _levels(nodes: tuple[Node, ...]) -> list[int]:
    if not nodes:
        return []
    return [
        len(nodes),
        *_levels(tuple(child for node in nodes for child in node.children)),
    ]


def _page(warning: IngestWarning) -> int | None:
    page = (warning.locator or {}).get(PAGE_FIELD)
    return page if isinstance(page, int) else None


def _pages_with_ocr(lines: list[IngestLine]) -> list[int]:
    pages = {
        line.locator.get(PAGE_FIELD)
        for line in lines
        if isinstance(line, PassageLine) and line.ocr
    }
    return sorted(page for page in pages if isinstance(page, int))


def _origin(tree: UnitTree) -> StructureOrigin | None:
    origins = Counter(leaf.structure_origin for leaf in tree.leaves())
    return origins.most_common(1)[0][0] if origins else None


def build_report(
    source_id: str,
    lines: list[IngestLine],
    tree: UnitTree,
    ingestor: str,
    version: str,
    started_at: datetime,
    ended_at: datetime,
) -> IngestReport:
    leaves = tree.leaves()
    seconds = [leaf.seconds for leaf in leaves if leaf.seconds is not None]
    warnings = list(tree.warnings)
    return IngestReport(
        source_id=source_id,
        ingestor=ingestor,
        ingestor_version=version,
        started_at=started_at.isoformat(),
        ended_at=ended_at.isoformat(),
        state=RunState.DONE,
        structure_origin=_origin(tree),
        units_per_level=_levels(tree.roots),
        leaf_count=len(leaves),
        leaf_words=_spread([leaf.words for leaf in leaves]),
        leaf_seconds=_spread(seconds) if seconds else None,
        pages_without_text=sorted(
            {
                p
                for w in warnings
                if w.code == PAGE_WITHOUT_TEXT and (p := _page(w)) is not None
            }
        ),
        pages_with_ocr=_pages_with_ocr(lines),
        formulas_failed=[
            FormulaFailure(page=_page(w), message=w.message)
            for w in warnings
            if w.code == FORMULA_FAILED
        ],
        warnings=[
            ReportWarning(code=w.code, message=w.message, locator=w.locator)
            for w in warnings
        ],
        error=None,
    )


def failed_report(
    source_id: str,
    ingestor: str | None,
    version: str | None,
    started_at: datetime,
    ended_at: datetime,
    error: ReportError,
) -> IngestReport:
    return IngestReport(
        source_id=source_id,
        ingestor=ingestor,
        ingestor_version=version,
        started_at=started_at.isoformat(),
        ended_at=ended_at.isoformat(),
        state=RunState.FAILED,
        structure_origin=None,
        units_per_level=[],
        leaf_count=0,
        leaf_words=_spread([]),
        leaf_seconds=None,
        pages_without_text=[],
        pages_with_ocr=[],
        formulas_failed=[],
        warnings=[],
        error=error,
    )
