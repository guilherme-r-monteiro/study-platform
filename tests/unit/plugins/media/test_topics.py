from passages import build_passages
from topics import topic_groups

from organon.speech.transcriber import Segment


def talk(count: int, change_at: int) -> list[Segment]:
    return [Segment(i * 10.0, (i + 1) * 10.0, "sea" if i < change_at else "law") for i in range(count)]


def embed(texts: list[str]) -> list[list[float]]:
    return [[0.0, 1.0] if "law" in text else [1.0, 0.0] for text in texts]


def test_cut_at_similarity_drop() -> None:
    segments = talk(60, 30)
    groups = topic_groups(build_passages(segments), segments, 100, embed)
    assert len(groups) == 2
    assert abs(groups[1][0].start_s - 300.0) <= 30.0
    assert [p for group in groups for p in group] == build_passages(segments)


def test_one_topic_gives_one_group() -> None:
    segments = talk(60, 60)
    assert len(topic_groups(build_passages(segments), segments, 100, embed)) == 1


def test_short_media_gives_no_units() -> None:
    segments = talk(9, 4)
    assert topic_groups(build_passages(segments), segments, 300, embed) == []
