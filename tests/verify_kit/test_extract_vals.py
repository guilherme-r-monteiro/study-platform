import json
import subprocess
import sys
from pathlib import Path

STEP_A = """# A

## 2. Depends on

Nothing.

## 7. VALs

```gherkin
Scenario: VAL_DEV_A_1
```

```bash
run_val.sh VAL_DEV_A_1 -- "true"
```

## 8. Out of scope
"""

STEP_B = """# B

## 2. Depends on

| Step | What it gives |
|---|---|
| A | not an id |
| S01A, S02D (through S06B) | things |

## 7. VALs

  # limit: webkit-only (no AAC in Chromium)

```bash
run_val.sh VAL_DEV_B_1 -- "echo b"
```

```bash
run_val.sh VAL_DEV_B_2 -- "echo b2"
```

## 8. Out of scope
"""

STEP_S01A = "# S01A\n\n## 2. Depends on\n\n| Step | x |\n|---|---|\n| F0 | kit |\n\n## 7. VALs\n\n```bash\nrun_val.sh VAL_DEV_S01A_1 -- true\n```\n"
STEP_F0 = "# F0\n\n## 2. Depends on\n\nNothing.\n\n## 7. VALs\n\n```bash\nrun_val.sh VAL_DEV_F0_1 -- true\n```\n"
STEP_S02D = "# S02D\n\n## 2. Depends on\n\n| Step | x |\n|---|---|\n| S01A | y |\n\n## 7. VALs\n"


def extract(kit_dir: Path, steps_dir: Path, step: str, mode: str) -> str:
    return subprocess.run(
        [sys.executable, str(kit_dir / "extract_vals.py"), step, "--steps-dir", str(steps_dir), mode],
        capture_output=True, text=True, check=True,
    ).stdout


def make_steps(tmp_path: Path) -> Path:
    folder = tmp_path / "steps"
    folder.mkdir()
    for name, text in {"F0-kit": STEP_F0, "S01A-base": STEP_S01A, "S02D-host": STEP_S02D, "B-two": STEP_B, "A-one": STEP_A}.items():
        (folder / f"{name}.md").write_text(text)
    return folder


def test_order_puts_dependencies_first_without_repeats(kit_dir, tmp_path):
    folder = make_steps(tmp_path)

    assert extract(kit_dir, folder, "S02D", "--order").split() == ["F0", "S01A", "S02D"]


def test_script_holds_the_bash_blocks_of_the_vals_section_only(kit_dir, tmp_path):
    folder = make_steps(tmp_path)

    script = extract(kit_dir, folder, "A", "--script")

    assert 'run_val.sh VAL_DEV_A_1 -- "true"' in script
    assert "Scenario" not in script


def test_limit_comment_sets_profiles_for_the_next_block_only(kit_dir, tmp_path):
    script = extract(kit_dir, make_steps(tmp_path), "B", "--script")

    first, second = script.index("VAL_DEV_B_1"), script.index("VAL_DEV_B_2")
    assert script.index("export VAL_PROFILES=iphone14") < first
    assert script.index("unset VAL_PROFILES", script.index("export VAL_PROFILES=iphone14")) < second


def test_skip_slow_runs_every_command_but_pytest_and_browser_checks(kit_dir, kit_env, evidence, tmp_path):
    folder = make_steps(tmp_path)
    (folder / "C-mixed.md").write_text(
        "# C\n\n## 7. VALs\n\n```bash\necho seed > \"$WORK/seed.txt\"\n"
        "run_val.sh VAL_DEV_C_1 -- \"echo api > $WORK/api.txt\"\n"
        "run_val.sh VAL_DEV_C_2 -- \"python -m pytest -q x; echo t > $WORK/pytest.txt\"\n"
        "run_val.sh VAL_DEV_C_3 -- \"browse.py --val x; echo b > $WORK/browse.txt\"\n```\n"
    )

    script = extract(kit_dir, folder, "C", "--skip-slow")
    subprocess.run(["bash", "-c", script], env=kit_env, check=True)

    assert (tmp_path / "seed.txt").read_text() == "seed\n"
    assert (tmp_path / "api.txt").read_text() == "api\n"
    assert not (tmp_path / "pytest.txt").exists()
    assert not (tmp_path / "browse.txt").exists()
    assert [json.loads(line)["val"] for line in (evidence / "results.jsonl").read_text().splitlines()] == ["VAL_DEV_C_1"]
