import json
import subprocess
from pathlib import Path


def write_result(evidence: Path, val: str, code: int, output: str = "") -> None:
    folder = evidence / val
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "cmd.txt").write_text(f"command of {val}\n")
    (folder / "out.txt").write_text(output)
    (folder / "exit.txt").write_text(f"{code}\n")
    with (evidence / "results.jsonl").open("a") as results:
        results.write(json.dumps({"val": val, "exit": code, "seconds": 2, "at": "2026-12-06T10:00:00+00:00"}) + "\n")


def make_report(kit_dir: Path, env: dict[str, str]) -> str:
    return subprocess.run(
        [str(kit_dir / "report.py")], env=env, capture_output=True, text=True, check=True
    ).stdout


def test_fail_line_makes_fail_result(kit_dir, kit_env, evidence):
    (evidence / "commit.txt").write_text("abc123\n")
    write_result(evidence, "VAL_DEV_F0_1", 0)
    write_result(evidence, "VAL_DEV_F0_2.1", 0)
    write_result(evidence, "VAL_DEV_F0_2.2", 1, "\n".join(f"line {n}" for n in range(60)))

    report = make_report(kit_dir, kit_env)

    assert "# Verification report: F0" in report
    assert "| Result | FAIL |" in report
    assert "| Commit | abc123 |" in report
    assert "| VAL_DEV_F0_1 | 1 | pass |" in report
    assert "| VAL_DEV_F0_2 | 2 | fail |" in report
    failures = report.split("## 4. Failures")[1]
    assert "VAL_DEV_F0_2.2" in failures
    assert "line 59" in failures and "line 19" not in failures


def test_all_zero_exits_make_pass_result(kit_dir, kit_env, evidence):
    write_result(evidence, "VAL_DEV_F0_1", 0)
    write_result(evidence, "VAL_DEV_S01A_1", 0)
    (evidence / "VAL_DEV_F0_1" / "index-desktop.png").write_bytes(b"png")

    report = make_report(kit_dir, kit_env)

    assert "| Result | PASS |" in report
    regression = report.split("## 2. Regression VALs")[1].split("## 3.")[0]
    assert "VAL_DEV_S01A_1" in regression
    assert "| VAL_DEV_F0_1 | index-desktop.png" not in report
    assert "| VAL_DEV_F0_1 | desktop | index-desktop.png |" in report
    assert report.split("## 4. Failures")[1].strip() == "(none)"


def test_no_results_is_a_fail(kit_dir, kit_env):
    assert "| Result | FAIL |" in make_report(kit_dir, kit_env)
