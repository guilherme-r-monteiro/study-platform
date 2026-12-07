from organon.speech.transcriber import Segment

MIN_PASSAGE_S = 30.0
MAX_PASSAGE_S = 60.0


def _joined(segments: list[Segment]) -> Segment:
    return Segment(segments[0].start_s, segments[-1].end_s, " ".join(s.text for s in segments))


def build_passages(segments: list[Segment]) -> list[Segment]:
    groups: list[list[Segment]] = []
    current: list[Segment] = []
    for segment in segments:
        if current and segment.end_s - current[0].start_s > MAX_PASSAGE_S:
            groups.append(current)
            current = []
        current = [*current, segment]
        if segment.end_s - current[0].start_s >= MIN_PASSAGE_S:
            groups.append(current)
            current = []
    return [_joined(group) for group in [*groups, current] if group]


def media_locator(start_s: float, end_s: float) -> dict[str, float]:
    return {"start_s": round(start_s, 2), "end_s": round(end_s, 2)}


def unit_line(ref: str, ordinal: int, title: str, origin: str, start_s: float, end_s: float) -> dict[str, object]:
    return {
        "kind": "unit",
        "ref": ref,
        "parent_ref": None,
        "ordinal": ordinal,
        "title": title,
        "structure_origin": origin,
        "locator_start": media_locator(start_s, end_s),
        "locator_end": media_locator(start_s, end_s),
    }


def passage_lines(unit_ref: str, passages: list[Segment]) -> list[dict[str, object]]:
    return [
        {
            "kind": "passage",
            "unit_ref": unit_ref,
            "ordinal": ordinal,
            "text": passage.text,
            "locator": media_locator(passage.start_s, passage.end_s),
            "ocr": False,
        }
        for ordinal, passage in enumerate(passages)
    ]
