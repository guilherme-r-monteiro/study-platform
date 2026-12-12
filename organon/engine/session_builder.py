from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from organon.engine.interleave import mix_block

from pydantic import JsonValue

from organon.engine.fading import DEFAULT_AFTER_CORRECT, hidden_solutions
from organon.engine.grade.model import StepScore

Device = Literal["phone", "computer"]
GroupKind = Literal["confusable", "skill"]
MemberKind = Literal["unit", "item"]
EntryContext = Literal["review", "pretest"]

DEVICE_CAPABILITIES: dict[Device, frozenset[str]] = {
    "computer": frozenset({"microphone", "camera", "midi", "keyboard", "wide-screen"}),
    "phone": frozenset({"microphone", "camera"}),
}
UNIT_RECALL_TASK_KIND = "unit_recall"
UNIT_RECALL_MINUTES = 5.0
REVIEW_CONTEXT: EntryContext = "review"
PRETEST_CONTEXT: EntryContext = "pretest"
STEPS_TYPE = "steps@1"


@dataclass(frozen=True)
class Candidate:
    item_id: str
    unit_id: str
    unit_ordinal: int
    created_at: datetime
    is_new: bool
    due: datetime | None
    retrievability: float | None
    needs_devices: frozenset[str]
    needs_services: frozenset[str]
    unit_started: bool


@dataclass(frozen=True)
class Group:
    group_id: str
    kind: GroupKind
    member_kind: MemberKind
    members: tuple[str, ...]


@dataclass(frozen=True)
class SessionEntry:
    item_id: str
    unit_id: str
    context: EntryContext
    is_new: bool
    variant: dict[str, Any] | None = None


def build_session(
    candidates: Iterable[Candidate],
    device: Device,
    groups: Iterable[Group],
    day_end: datetime,
    new_limit: int,
    services: frozenset[str],
) -> list[SessionEntry]:
    runnable = [candidate for candidate in candidates if _can_run(candidate, device, services)]
    ordered = _due_reviews(runnable, day_end) + _new_items(runnable, new_limit)
    entries = [_entry(candidate) for candidate in ordered]
    for group in groups:
        entries = _interleave(entries, group)
    return entries


def runnable_item_ids(candidates: Iterable[Candidate], device: Device, services: frozenset[str]) -> frozenset[str]:
    return frozenset(c.item_id for c in candidates if _can_run(c, device, services))


def _can_run(candidate: Candidate, device: Device, services: frozenset[str]) -> bool:
    return candidate.needs_devices <= DEVICE_CAPABILITIES[device] and candidate.needs_services <= services


def _due_reviews(candidates: list[Candidate], day_end: datetime) -> list[Candidate]:
    due = [c for c in candidates if not c.is_new and c.due is not None and c.due <= day_end]
    return sorted(due, key=lambda c: (c.retrievability if c.retrievability is not None else 0.0, c.item_id))


def _path_order(candidate: Candidate) -> tuple[int, datetime]:
    return candidate.unit_ordinal, candidate.created_at


def _new_items(candidates: list[Candidate], new_limit: int) -> list[Candidate]:
    agent_items = sorted((c for c in candidates if c.is_new and c.unit_started), key=_path_order)
    new_units = sorted((c for c in candidates if c.is_new and not c.unit_started), key=_path_order)
    return (agent_items + new_units)[: max(new_limit, 0)]


def _entry(candidate: Candidate) -> SessionEntry:
    return SessionEntry(
        item_id=candidate.item_id, unit_id=candidate.unit_id, context=REVIEW_CONTEXT, is_new=candidate.is_new
    )


def _member_of(entry: SessionEntry, group: Group) -> str | None:
    key = entry.unit_id if group.member_kind == "unit" else entry.item_id
    return key if key in group.members else None


def _block_order(members: list[SessionEntry], group: Group) -> list[SessionEntry]:
    if group.kind == "skill":
        return members
    return sorted(members, key=lambda entry: group.members.index(_member_of(entry, group)))


def _block_key(entry: SessionEntry, group: Group) -> str:
    return entry.unit_id if group.kind == "skill" else _member_of(entry, group) or ""


def _interleave(entries: list[SessionEntry], group: Group) -> list[SessionEntry]:
    positions = [index for index, entry in enumerate(entries) if _member_of(entry, group) is not None]
    if not positions:
        return entries
    members = [entry for entry in entries if _member_of(entry, group) is not None]
    block = mix_block(_block_order(members, group), lambda entry: _block_key(entry, group))
    rest = [entry for entry in entries if _member_of(entry, group) is None]
    start = positions[0]
    return rest[:start] + block + rest[start:]


def with_hidden_solutions(
    type_name: str, body: dict[str, JsonValue], step_history: list[StepScore]
) -> dict[str, JsonValue]:
    fading = body.get("fading")
    if type_name != STEPS_TYPE or not isinstance(fading, dict):
        return body
    after_correct = fading.get("after_correct", DEFAULT_AFTER_CORRECT)
    hidden = hidden_solutions(step_history, after_correct if isinstance(after_correct, int) else DEFAULT_AFTER_CORRECT)
    return {**body, "hidden_solutions": sorted(hidden)}
