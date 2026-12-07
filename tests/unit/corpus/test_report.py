from datetime import datetime

from organon.corpus.report import build_report
from corpus.corpus_helpers import leaf, parent, tree

STARTED = datetime.fromisoformat("2026-12-07T10:00:00+00:00")
ENDED = datetime.fromisoformat("2026-12-07T10:00:05+00:00")


def test_counts_and_leaf_sizes() -> None:
    fixed = tree(
        parent("Chapter 1", [leaf("1.1", [100, 50]), leaf("1.2", [300])]),
        parent("Chapter 2", [leaf("2.1", [20]), parent("2.2", [leaf("2.2.1", [400]), leaf("2.2.2", [90])])]),
    )
    report = build_report("src-1", [], fixed, "text", "1.0.0", STARTED, ENDED)
    assert report.units_per_level == [2, 4, 2]
    assert report.leaf_count == 5
    assert (report.leaf_words.min, report.leaf_words.median, report.leaf_words.max) == (20, 150, 400)
    assert report.leaf_seconds is None
    assert (report.ingestor, report.ingestor_version, report.state) == ("text", "1.0.0", "done")
    assert report.structure_origin == "heading"
    assert report.started_at == STARTED.isoformat()
