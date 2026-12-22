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


def test_setup_runs_checks_without_a_record_and_skips_pytest_and_browser_checks(kit_dir, kit_env, evidence, tmp_path):
    folder = make_steps(tmp_path)
    (folder / "C-mixed.md").write_text(
        "# C\n\n## 7. VALs\n\n```bash\necho seed > \"$WORK/seed.txt\"\n"
        "run_val.sh VAL_DEV_C_1 -- \"echo api > $WORK/api.txt\"\n"
        "run_val.sh VAL_DEV_C_2 -- \"python -m pytest -q x; echo t > $WORK/pytest.txt\"\n"
        "run_val.sh VAL_DEV_C_3 -- \"browse.py --val x; echo b > $WORK/browse.txt\"\n```\n"
    )

    script = extract(kit_dir, folder, "C", "--setup")
    subprocess.run(["bash", "-c", script], env=kit_env, check=True)

    assert (tmp_path / "seed.txt").read_text() == "seed\n"
    assert (tmp_path / "api.txt").read_text() == "api\n"
    assert not (tmp_path / "pytest.txt").exists()
    assert not (tmp_path / "browse.txt").exists()
    assert not (evidence / "results.jsonl").exists()


STEP_SETUP = """# E

## 7. VALs

Setup: protocol section 3 with `STEP=E`, then `serve.sh start`.
Save SEED_SUBJECT of the protocol and run it.

Save this script as `$WORK/helper.py`. It prints ok.

```python
print("ok")
```

A helper (save as `$WORK/post.sh`, `chmod +x`):

```bash
run_val.sh VAL_DEV_E_1 -- "python $WORK/helper.py"
```

```sh
echo post
```

Then this seed (`$WORK/seed_extra.json`):

```json
{"steps": []}
```
"""

PROTOCOL = """# Protocol

## 7. Test data

### 7.3 Seeds

**SEED_SUBJECT** (minimum S01A)

```json
{"steps": [{"op": "create_subject"}]}
```
"""

STUB = '#!/usr/bin/env bash\necho "$(basename "$0") $*" >> "$WORK/calls.log"\n'


def stub_tools(tmp_path: Path, env: dict[str, str]) -> dict[str, str]:
    folder = tmp_path / "stubs"
    folder.mkdir()
    for name in ("serve.sh", "apiseq.py"):
        (folder / name).write_text(STUB)
        (folder / name).chmod(0o755)
    return {**env, "PATH": f"{folder}:{env['PATH']}"}


def make_setup_steps(tmp_path: Path) -> Path:
    folder = make_steps(tmp_path)
    (folder / "E-setup.md").write_text(STEP_SETUP)
    (tmp_path / "verification-protocol.md").write_text(PROTOCOL)
    return folder


def test_setup_starts_the_server_runs_the_named_seeds_and_writes_saved_files(kit_dir, kit_env, tmp_path):
    folder = make_setup_steps(tmp_path)

    script = extract(kit_dir, folder, "E", "--setup")
    subprocess.run(["bash", "-c", script], env=stub_tools(tmp_path, kit_env), check=True)

    assert (tmp_path / "calls.log").read_text().splitlines() == [
        "serve.sh stop",
        "serve.sh start",
        f"apiseq.py {tmp_path}/seed_subject.json --vars {tmp_path}/evidence/vars.json",
    ]
    assert (tmp_path / "seed_subject.json").read_text() == '{"steps": [{"op": "create_subject"}]}\n'
    assert (tmp_path / "helper.py").read_text() == 'print("ok")\n'
    assert (tmp_path / "seed_extra.json").read_text() == '{"steps": []}\n'
    assert not (tmp_path / "post.sh").exists()


def test_script_writes_saved_files_before_the_vals_that_follow(kit_dir, tmp_path):
    script = extract(kit_dir, make_setup_steps(tmp_path), "E", "--script")

    assert script.index('cat > "$WORK/helper.py"') < script.index("VAL_DEV_E_1")


def test_setup_leaves_the_server_to_a_step_whose_bash_starts_it(kit_dir, tmp_path):
    folder = make_setup_steps(tmp_path)
    (folder / "G-own.md").write_text(
        "# G\n\n## 7. VALs\n\nSetup: then `serve.sh start`.\nRun SEED_SUBJECT first.\n\n"
        "```bash\nserve.sh start\napiseq.py \"$WORK/SEED_SUBJECT.json\"\n```\n"
    )

    script = extract(kit_dir, folder, "G", "--script")

    assert script.count("serve.sh start") == 1
    assert "seed_subject.json" not in script


def test_setup_starts_the_server_when_only_a_later_val_starts_it(kit_dir, kit_env, tmp_path):
    folder = make_setup_steps(tmp_path)
    (folder / "H-late.md").write_text(
        "# H\n\n## 7. VALs\n\nSetup: then `serve.sh start`.\nRun SEED_SUBJECT first.\n\n"
        "```bash\nrun_val.sh VAL_DEV_H_1 -- \"true\"\n```\n\n"
        "```bash\nserve.sh stop\nserve.sh start\napiseq.py late.json\n```\n"
    )

    script = extract(kit_dir, folder, "H", "--setup")
    subprocess.run(["bash", "-c", script], env=stub_tools(tmp_path, kit_env), check=True)

    assert (tmp_path / "calls.log").read_text().splitlines() == [
        "serve.sh stop",
        "serve.sh start",
        f"apiseq.py {tmp_path}/seed_subject.json --vars {tmp_path}/evidence/vars.json",
        "serve.sh stop",
        "serve.sh start",
        "apiseq.py late.json",
    ]


STEP_SEED_SOURCES = """# J

## 7. VALs

Seed `SEED_TODAY` (minimum J) opens today:

```bash
cat > "$WORK/SEED_TODAY.json" <<'JSON'
{"steps": [{"op": "get_today"}]}
JSON
```

Seed `SEED_TIME_14x15` (minimum J). Save as `$WORK/seed_time.py`:

```python
import os
open(os.environ["WORK"] + "/calls.log", "a").write("seed_time.py\\n")
```
"""


def write_step(folder: Path, step: str, setup: str, bash: str) -> None:
    (folder / f"{step}-step.md").write_text(f"# {step}\n\n## 7. VALs\n\n{setup}\n\n```bash\n{bash}\n```\n")


def test_setup_line_seeds_run_in_order_from_the_protocol_and_the_step_files(kit_dir, kit_env, tmp_path):
    folder = make_setup_steps(tmp_path)
    (folder / "J-seeds.md").write_text(STEP_SEED_SOURCES)
    write_step(folder, "K", "Setup: `serve.sh start`, then SEED_SUBJECT, SEED_TODAY, `SEED_TIME_14x15` of J.", "true")
    (tmp_path / "seed_time.py").write_text("script of another step\n")

    script = extract(kit_dir, folder, "K", "--script")
    subprocess.run(["bash", "-c", script], env=stub_tools(tmp_path, kit_env), check=True)

    assert (tmp_path / "calls.log").read_text().splitlines() == [
        "serve.sh stop",
        "serve.sh start",
        f"apiseq.py {tmp_path}/seed_subject.json --vars {tmp_path}/evidence/vars.json",
        f"apiseq.py {tmp_path}/seed_today.json --vars {tmp_path}/evidence/vars.json",
        "seed_time.py",
    ]
    assert (tmp_path / "seed_today.json").read_text() == '{"steps": [{"op": "get_today"}]}\n'
    assert (tmp_path / "seed_time.py").read_text() == "script of another step\n"


def test_setup_line_seed_that_the_bash_runs_does_not_run_twice(kit_dir, kit_env, tmp_path):
    folder = make_setup_steps(tmp_path)
    (folder / "J-seeds.md").write_text(STEP_SEED_SOURCES)
    write_step(
        folder, "K", "Setup: SEED_SUBJECT, then SEED_TODAY.",
        'apiseq.py "$WORK/SEED_SUBJECT.json" --vars "$EVIDENCE/vars.json"\n'
        'apiseq.py "$WORK/SEED_TODAY.json" --vars "$EVIDENCE/other.json"',
    )

    script = extract(kit_dir, folder, "K", "--script")
    subprocess.run(["bash", "-c", script], env=stub_tools(tmp_path, kit_env), check=True)

    assert (tmp_path / "calls.log").read_text().splitlines() == [
        f"apiseq.py {tmp_path}/seed_today.json --vars {tmp_path}/evidence/vars.json",
        f"apiseq.py {tmp_path}/SEED_SUBJECT.json --vars {tmp_path}/evidence/vars.json",
        f"apiseq.py {tmp_path}/SEED_TODAY.json --vars {tmp_path}/evidence/other.json",
    ]


def test_seed_without_a_definition_stops_with_the_step_and_the_seed(kit_dir, tmp_path):
    folder = make_setup_steps(tmp_path)
    write_step(folder, "K", "Setup: SEED_SUBJECT, then SEED_MISSING.", "true")

    result = subprocess.run(
        [sys.executable, str(kit_dir / "extract_vals.py"), "K", "--steps-dir", str(folder), "--script"],
        capture_output=True, text=True, check=False,
    )

    assert result.returncode == 1
    assert result.stdout == ""
    assert "K names SEED_MISSING" in result.stderr
