import json
import subprocess
from pathlib import Path


def run_val(kit_dir: Path, env: dict[str, str], *args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(kit_dir / "run_val.sh"), *args], env=env, input=stdin, capture_output=True, text=True, check=False
    )


def test_records_exit_code_and_output(kit_dir, kit_env, evidence):
    result = run_val(kit_dir, kit_env, "VAL_X_1", "--", "echo hello; echo oops >&2; exit 3")

    assert result.returncode == 3
    folder = evidence / "VAL_X_1"
    assert (folder / "cmd.txt").read_text().strip() == "echo hello; echo oops >&2; exit 3"
    assert sorted((folder / "out.txt").read_text().split()) == ["hello", "oops"]
    assert (folder / "exit.txt").read_text().strip() == "3"
    lines = (evidence / "results.jsonl").read_text().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["val"] == "VAL_X_1"
    assert record["exit"] == 3
    assert isinstance(record["seconds"], int)
    assert record["at"].startswith("20")


def test_pipe_failure_is_a_failure(kit_dir, kit_env, evidence):
    result = run_val(kit_dir, kit_env, "VAL_X_2", "--", "false | true")

    assert result.returncode == 1
    assert json.loads((evidence / "results.jsonl").read_text())["exit"] == 1


def test_several_arguments_run_as_one_command_and_keep_standard_input(kit_dir, kit_env, evidence):
    result = run_val(kit_dir, kit_env, "VAL_X_3", "--", "python3", "-", stdin="print('from stdin')")

    assert result.returncode == 0
    assert (evidence / "VAL_X_3" / "out.txt").read_text().strip() == "from stdin"


def test_each_run_appends_one_line(kit_dir, kit_env, evidence):
    run_val(kit_dir, kit_env, "VAL_X_4.1", "--", "true")
    run_val(kit_dir, kit_env, "VAL_X_4.2", "--", "true")

    assert len((evidence / "results.jsonl").read_text().splitlines()) == 2


def test_refuses_to_run_without_evidence_folder(kit_dir, kit_env):
    env = {key: value for key, value in kit_env.items() if key != "EVIDENCE"}

    result = run_val(kit_dir, env, "VAL_X_5", "--", "true")

    assert result.returncode == 2
    assert "EVIDENCE" in result.stderr


def test_identical_pytest_command_runs_once_and_both_vals_keep_evidence(kit_dir, kit_env, evidence, tmp_path):
    command = f"python -m pytest --version > /dev/null 2>&1; echo ran >> {tmp_path}/runs.txt; echo suite; exit 4"

    first = run_val(kit_dir, kit_env, "VAL_X_P1", "--", command)
    second = run_val(kit_dir, kit_env, "VAL_X_P2", "--", command)

    assert (first.returncode, second.returncode) == (4, 4)
    assert (tmp_path / "runs.txt").read_text() == "ran\n"
    assert (evidence / "VAL_X_P1" / "out.txt").read_text() == (evidence / "VAL_X_P2" / "out.txt").read_text() == "suite\n"
    assert [json.loads(line)["exit"] for line in (evidence / "results.jsonl").read_text().splitlines()] == [4, 4]


def test_pytest_command_does_not_get_the_legacy_database_variables(kit_dir, kit_env, evidence):
    env = {**kit_env, "ORGANON_LEGACY_DB": "legacy.sqlite", "PSCPP_DB": "legacy.sqlite"}

    run_val(kit_dir, env, "VAL_X_8", "--", "python -m pytest --version > /dev/null 2>&1; echo ${ORGANON_LEGACY_DB-unset} ${PSCPP_DB-unset}")

    assert (evidence / "VAL_X_8" / "out.txt").read_text().strip() == "unset unset"
