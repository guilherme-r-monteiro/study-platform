from dataclasses import dataclass, field
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from organon.errors import ErrorCode, Invalid

Locator = dict[str, JsonValue]

FALLBACK_WARNING = "structure_fallback_range"
FALLBACK_TITLE = "Part {number}"
START_SECONDS = "start_s"
END_SECONDS = "end_s"


class StructureOrigin(StrEnum):
    TOC = "toc"
    HEADING = "heading"
    MEDIA_CHAPTER = "media_chapter"
    TOPIC_CUT = "topic_cut"
    PAGE_RANGE = "page_range"
    MANUAL = "manual"


class LineKind(StrEnum):
    UNIT = "unit"
    PASSAGE = "passage"
    FIGURE = "figure"
    WARNING = "warning"


class CorpusParams(BaseModel):
    leaf_min_words: int = Field(default=1000, ge=1)
    leaf_max_words: int = Field(default=6000, ge=1)
    leaf_min_seconds: int = Field(default=300, ge=1)
    leaf_max_seconds: int = Field(default=1800, ge=1)
    numbering_patterns: list[str] = []
    default_ingestors: dict[str, str] = {}


class IngestLineModel(BaseModel):
    model_config = ConfigDict(frozen=True)


class UnitLine(IngestLineModel):
    ref: str
    parent_ref: str | None
    ordinal: int
    title: str
    structure_origin: StructureOrigin
    locator_start: Locator
    locator_end: Locator


class PassageLine(IngestLineModel):
    unit_ref: str
    ordinal: int
    text: str
    locator: Locator
    ocr: bool


class FigureLine(IngestLineModel):
    unit_ref: str
    file: str
    page: int | None
    region: list[float] | None
    caption: str | None


class IngestWarning(IngestLineModel):
    code: str
    message: str
    locator: Locator | None


IngestLine = UnitLine | PassageLine | FigureLine | IngestWarning


@dataclass(frozen=True)
class Passage:
    text: str
    locator: Locator
    ocr: bool = False
    passage_id: str | None = None

    @property
    def words(self) -> int:
        return len(self.text.split())

    @property
    def seconds(self) -> float | None:
        start, end = self.locator.get(START_SECONDS), self.locator.get(END_SECONDS)
        if isinstance(start, int | float) and isinstance(end, int | float):
            return float(end) - float(start)
        return None


@dataclass(frozen=True)
class Figure:
    file: str
    page: int | None
    region: list[float] | None
    caption: str | None


@dataclass(frozen=True)
class Node:
    title: str
    structure_origin: StructureOrigin
    locator_start: Locator
    locator_end: Locator
    children: tuple["Node", ...] = ()
    passages: tuple[Passage, ...] = ()
    figures: tuple[Figure, ...] = ()
    unit_id: str | None = None

    @property
    def is_leaf(self) -> bool:
        return not self.children

    @property
    def words(self) -> int:
        if self.is_leaf:
            return sum(passage.words for passage in self.passages)
        return sum(child.words for child in self.children)

    @property
    def seconds(self) -> float | None:
        parts = (
            [p.seconds for p in self.passages]
            if self.is_leaf
            else [c.seconds for c in self.children]
        )
        timed = [part for part in parts if part is not None]
        return sum(timed) if timed else None

    def leaves(self) -> list["Node"]:
        if self.is_leaf:
            return [self]
        return [leaf for child in self.children for leaf in child.leaves()]


@dataclass(frozen=True)
class UnitTree:
    roots: tuple[Node, ...]
    warnings: tuple[IngestWarning, ...] = field(default=())

    def leaves(self) -> list[Node]:
        return [leaf for root in self.roots for leaf in root.leaves()]


def _violation(message: str) -> Invalid:
    return Invalid(ErrorCode.SCHEMA_VIOLATION, message)


def _children_of(units: list[UnitLine], parent_ref: str | None) -> list[UnitLine]:
    return sorted(
        (unit for unit in units if unit.parent_ref == parent_ref),
        key=lambda unit: unit.ordinal,
    )


def _node(
    unit: UnitLine,
    units: list[UnitLine],
    passages: dict[str, list[PassageLine]],
    figures: dict[str, list[FigureLine]],
) -> Node:
    children = tuple(
        _node(child, units, passages, figures)
        for child in _children_of(units, unit.ref)
    )
    own = sorted(passages.get(unit.ref, []), key=lambda passage: passage.ordinal)
    if children and own:
        raise _violation(
            f"unit {unit.ref} has child units and passages; a passage must be in a leaf unit"
        )
    return Node(
        title=unit.title,
        structure_origin=unit.structure_origin,
        locator_start=unit.locator_start,
        locator_end=unit.locator_end,
        children=children,
        passages=tuple(Passage(p.text, p.locator, p.ocr) for p in own),
        figures=tuple(
            Figure(f.file, f.page, f.region, f.caption)
            for f in figures.get(unit.ref, [])
        ),
    )


def _check_refs(units: list[UnitLine], refs: list[str]) -> None:
    known = {unit.ref for unit in units}
    unknown = sorted({ref for ref in refs if ref not in known})
    if unknown:
        raise _violation(f"lines name units that do not exist: {', '.join(unknown)}")


def _grouped[T: (PassageLine, FigureLine)](
    lines: list[IngestLine], kind: type[T]
) -> dict[str, list[T]]:
    grouped: dict[str, list[T]] = {}
    for line in lines:
        if isinstance(line, kind):
            grouped.setdefault(line.unit_ref, []).append(line)
    return grouped


def build_tree(lines: list[IngestLine]) -> UnitTree:
    units = [line for line in lines if isinstance(line, UnitLine)]
    passages = _grouped(lines, PassageLine)
    figures = _grouped(lines, FigureLine)
    parent_refs = [unit.parent_ref for unit in units if unit.parent_ref is not None]
    _check_refs(units, [*parent_refs, *passages, *figures])
    roots = tuple(
        _node(unit, units, passages, figures) for unit in _children_of(units, None)
    )
    warnings = tuple(line for line in lines if isinstance(line, IngestWarning))
    return UnitTree(roots=roots, warnings=warnings)


def needs_fallback(tree: UnitTree) -> bool:
    return (
        len(tree.roots) == 1
        and tree.roots[0].is_leaf
        and tree.roots[0].structure_origin == StructureOrigin.PAGE_RANGE
    )


def _size_of(passage: Passage, timed: bool) -> float:
    return (passage.seconds or 0.0) if timed else passage.words


def cut_passages(
    passages: tuple[Passage, ...], limit: float, timed: bool
) -> list[tuple[Passage, ...]]:
    groups: list[tuple[Passage, ...]] = []
    current: tuple[Passage, ...] = ()
    for passage in passages:
        grown = sum(_size_of(p, timed) for p in current) + _size_of(passage, timed)
        if current and grown > limit:
            groups.append(current)
            current = ()
        current = (*current, passage)
    return [*groups, current] if current else groups


def range_leaf(
    title: str, origin: StructureOrigin, passages: tuple[Passage, ...]
) -> Node:
    return Node(
        title=title,
        structure_origin=origin,
        locator_start=passages[0].locator,
        locator_end=passages[-1].locator,
        passages=passages,
    )


def fallback_ranges(passages: tuple[Passage, ...], params: CorpusParams) -> UnitTree:
    timed = any(passage.seconds is not None for passage in passages)
    limit = params.leaf_max_seconds if timed else params.leaf_max_words
    groups = cut_passages(passages, limit, timed)
    leaves = tuple(
        range_leaf(
            FALLBACK_TITLE.format(number=number), StructureOrigin.PAGE_RANGE, group
        )
        for number, group in enumerate(groups, start=1)
    )
    warning = IngestWarning(
        code=FALLBACK_WARNING,
        message="the source has no structure; fixed ranges were made",
        locator=None,
    )
    return UnitTree(roots=leaves, warnings=(warning,))
