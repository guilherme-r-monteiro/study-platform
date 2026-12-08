import json
from pathlib import Path

from passages import build_passages

from organon.plugins.index_file import BUILTIN_FOLDER, REPOSITORY_ROOT
from organon.plugins.worker_process import WorkerProcess
from organon.speech.transcriber import Segment

PLUGIN = REPOSITORY_ROOT / BUILTIN_FOLDER / "media"


def segments_of(seconds: float, count: int) -> list[Segment]:
    return [Segment(i * seconds, (i + 1) * seconds, f"s{i}") for i in range(count)]


def test_passages_are_30_to_60_seconds_at_segment_ends() -> None:
    segments = segments_of(7.0, 12)
    passages = build_passages(segments)
    assert [(p.start_s, p.end_s) for p in passages] == [(0.0, 35.0), (35.0, 70.0), (70.0, 84.0)]
    assert {p.end_s for p in passages} <= {s.end_s for s in segments}
    assert passages[0].text == "s0 s1 s2 s3 s4"


def test_long_segment_stays_whole() -> None:
    assert build_passages([Segment(0.0, 75.0, "long")]) == [Segment(0.0, 75.0, "long")]
    mixed = build_passages([Segment(0.0, 10.0, "a"), Segment(10.0, 85.0, "b")])
    assert [(p.start_s, p.end_s) for p in mixed] == [(0.0, 10.0), (10.0, 85.0)]


def test_worker_gives_the_expected_lines_for_the_fixture(tmp_path: Path) -> None:
    raw = PLUGIN / "fixtures" / "files" / "ten-seconds.wav"
    out = tmp_path / "out.jsonl"
    worker = WorkerProcess(PLUGIN, "worker/ingest.py")
    try:
        worker.call(
            "ingest",
            {"raw_path": str(raw), "source": {"title": "ten-seconds"}, "params": {}, "out_path": str(out)},
            30.0,
        )
    finally:
        worker.close()
    expected = PLUGIN / "fixtures" / "expected" / "ten-seconds.wav.jsonl"
    assert [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()] == [
        json.loads(line) for line in expected.read_text(encoding="utf-8").splitlines()
    ]
