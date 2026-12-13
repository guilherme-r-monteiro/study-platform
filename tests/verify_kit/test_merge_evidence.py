import json
import subprocess
from pathlib import Path


def make_part(parts: Path, step: str, records: list[dict]) -> None:
    part = parts / f"part-{step}-7"
    (part / f"VAL_DEV_{step}_1").mkdir(parents=True)
    (part / f"VAL_DEV_{step}_1" / "out.txt").write_text(step)
    (part / "server.log").write_text(step)
    (part / "commit.txt").write_text("abc\n")
    (part / "results.jsonl").write_text("".join(json.dumps(record) + "\n" for record in records))


def test_merges_parts_and_marks_a_missing_part_as_a_failure(kit_dir, kit_env, evidence, tmp_path):
    parts = tmp_path / "parts"
    make_part(parts, "S01A", [{"val": "VAL_DEV_S01A_1", "exit": 0, "seconds": 1, "at": "x"}])
    make_part(parts, "S01B", [{"val": "VAL_DEV_S01B_1", "exit": 0, "seconds": 2, "at": "x"}])

    subprocess.run([str(kit_dir / "merge_evidence.sh"), str(parts), "7", "S01A", "S01B", "S02A"], env=kit_env, check=True)

    records = [json.loads(line) for line in (evidence / "results.jsonl").read_text().splitlines()]
    assert [
        (record["val"], record["exit"]) for record in records
    ] == [("VAL_DEV_S01A_1", 0), ("VAL_DEV_S01B_1", 0), ("VAL_JOB_S02A", 1)]
    assert (evidence / "VAL_DEV_S01B_1" / "out.txt").read_text() == "S01B"
    assert (evidence / "jobs" / "S01A" / "server.log").read_text() == "S01A"
    assert (evidence / "commit.txt").read_text() == "abc\n"
