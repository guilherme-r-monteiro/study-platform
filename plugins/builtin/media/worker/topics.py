import math
import statistics
from collections.abc import Callable, Sequence

from organon.speech.transcriber import Segment

WINDOW_S = 45.0
STEP_S = 30.0
CUT_DEVIATIONS = 0.5
FLAT_TOLERANCE = 1e-6

Embed = Callable[[list[str]], Sequence[Sequence[float]]]


def windows(segments: list[Segment]) -> list[tuple[float, str]]:
    found: list[tuple[float, str]] = []
    first = 0
    while first < len(segments):
        start = segments[first].start_s
        last = first
        while last < len(segments) - 1 and segments[last].end_s - start < WINDOW_S:
            last += 1
        found.append((start, " ".join(s.text for s in segments[first : last + 1])))
        if last == len(segments) - 1:
            break
        following = first + 1
        while following < len(segments) and segments[following].start_s < start + STEP_S:
            following += 1
        first = following if following <= last else last + 1
    return found


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    norm = math.hypot(*a) * math.hypot(*b)
    return sum(float(x) * float(y) for x, y in zip(a, b, strict=True)) / norm if norm else 1.0


def cut_times(segments: list[Segment], embed: Embed) -> list[float]:
    found = windows(segments)
    if len(found) < 2:
        return []
    vectors = embed([text for _, text in found])
    similarities = [_cosine(a, b) for a, b in zip(vectors, vectors[1:])]
    limit = statistics.fmean(similarities) - CUT_DEVIATIONS * statistics.pstdev(similarities) - FLAT_TOLERANCE
    return [found[index + 1][0] for index, similarity in enumerate(similarities) if similarity < limit]


def topic_groups(
    passages: list[Segment], segments: list[Segment], leaf_min_seconds: float, embed: Embed
) -> list[list[Segment]]:
    if not passages or passages[-1].end_s < 2 * leaf_min_seconds:
        return []
    indexes = range(len(passages))
    nearest = {min(indexes, key=lambda i: abs(passages[i].start_s - cut)) for cut in cut_times(segments, embed)}
    bounds = [0, *sorted(nearest - {0}), len(passages)]
    return [passages[a:b] for a, b in zip(bounds, bounds[1:])]
