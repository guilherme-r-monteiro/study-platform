import json
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest


class StubState:
    def __init__(self) -> None:
        self.requests: list[tuple[str, dict]] = []
        self.job_polls = 0


@pytest.fixture
def stub():
    state = StubState()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
            state.requests.append((self.path, body))
            status, payload = self.answer(body)
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def answer(self, body):
            if self.path.endswith("/create"):
                return 200, {"subject_id": "s-1", "echo": body}
            if self.path.endswith("/job"):
                state.job_polls += 1
                return 200, {"state": "running" if state.job_polls <= 2 else "done"}
            if self.path.endswith("/missing"):
                return 404, {"errors": [{"code": "unknown_subject"}]}
            return 200, {"ok": True}

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    state.base = f"http://127.0.0.1:{server.server_address[1]}/api/v1"
    yield state
    server.shutdown()


def run_plan(kit_dir: Path, env: dict[str, str], tmp_path: Path, plan: dict, *extra: str):
    plan_file = tmp_path / "plan.json"
    plan_file.write_text(json.dumps(plan))
    return subprocess.run(
        [str(kit_dir / "apiseq.py"), str(plan_file), *extra], env=env, capture_output=True, text=True, check=False
    )


def test_substitutes_saved_and_environment_variables(kit_dir, kit_env, tmp_path, evidence, stub):
    plan = {"base": stub.base, "steps": [
        {"op": "create", "body": {"title": "T"}, "save": {"a": ".subject_id"}},
        {"op": "use", "body": {"saved": "${a}", "home": "${HOME}", "nested": {"list": ["x-${a}"]}}},
    ]}
    vars_file = evidence / "vars.json"

    result = run_plan(kit_dir, kit_env, tmp_path, plan, "--vars", str(vars_file))

    assert result.returncode == 0, result.stdout + result.stderr
    assert stub.requests[1][1] == {"saved": "s-1", "home": kit_env["HOME"], "nested": {"list": ["x-s-1"]}}
    assert json.loads(vars_file.read_text()) == {"a": "s-1"}


def test_vars_file_is_merged_and_read_back(kit_dir, kit_env, tmp_path, evidence, stub):
    vars_file = evidence / "vars.json"
    vars_file.write_text(json.dumps({"earlier": "e-1"}))
    plan = {"base": stub.base, "steps": [
        {"op": "create", "body": {"from_file": "${earlier}"}, "save": {"later": ".subject_id"}},
    ]}

    assert run_plan(kit_dir, kit_env, tmp_path, plan, "--vars", str(vars_file)).returncode == 0

    assert stub.requests[0][1] == {"from_file": "e-1"}
    assert json.loads(vars_file.read_text()) == {"earlier": "e-1", "later": "s-1"}


def test_whole_string_placeholder_keeps_the_value_type(kit_dir, kit_env, tmp_path, evidence, stub):
    plan = {"base": stub.base, "steps": [
        {"op": "create", "body": {}, "save": {"n": ".echo | length"}},
        {"op": "use", "body": {"count": "${n}"}},
    ]}

    assert run_plan(kit_dir, kit_env, tmp_path, plan, "--vars", str(evidence / "vars.json")).returncode == 0

    assert stub.requests[1][1] == {"count": 0}


def test_until_repeats_until_true(kit_dir, kit_env, tmp_path, evidence, stub):
    plan = {"base": stub.base, "steps": [
        {"op": "job", "body": {}, "until": '.state == "done"', "timeout_s": 20},
    ]}

    result = run_plan(kit_dir, kit_env, tmp_path, plan, "--vars", str(evidence / "vars.json"))

    assert result.returncode == 0, result.stdout + result.stderr
    assert stub.job_polls == 3


def test_until_fails_after_timeout(kit_dir, kit_env, tmp_path, evidence, stub):
    plan = {"base": stub.base, "steps": [
        {"op": "job", "body": {}, "until": '.state == "never"', "timeout_s": 2},
    ]}

    result = run_plan(kit_dir, kit_env, tmp_path, plan, "--vars", str(evidence / "vars.json"))

    assert result.returncode == 1
    assert "steps[0]" in result.stdout + result.stderr
    assert "timeout" in (result.stdout + result.stderr).lower()


def test_stops_at_first_failed_expect(kit_dir, kit_env, tmp_path, evidence, stub):
    plan = {"base": stub.base, "steps": [
        {"op": "create", "body": {}, "expect": ".subject_id == \"s-1\""},
        {"op": "create", "body": {}, "expect": ".subject_id == \"other\""},
        {"op": "create", "body": {}},
    ]}

    result = run_plan(kit_dir, kit_env, tmp_path, plan, "--vars", str(evidence / "vars.json"))

    assert result.returncode == 1
    assert "steps[1]" in result.stdout + result.stderr
    assert len(stub.requests) == 2


def test_status_must_match_expect_status(kit_dir, kit_env, tmp_path, evidence, stub):
    failing = {"base": stub.base, "steps": [{"op": "missing", "body": {}}]}
    passing = {"base": stub.base, "steps": [{"op": "missing", "body": {}, "expect_status": 404,
                                             "expect": ".errors[0].code == \"unknown_subject\""}]}

    assert run_plan(kit_dir, kit_env, tmp_path, failing, "--vars", str(evidence / "vars.json")).returncode == 1
    assert run_plan(kit_dir, kit_env, tmp_path, passing, "--vars", str(evidence / "vars.json")).returncode == 0


def test_unknown_variable_fails_the_step(kit_dir, kit_env, tmp_path, evidence, stub):
    plan = {"base": stub.base, "steps": [{"op": "create", "body": {"x": "${NO_SUCH_VARIABLE_F0}"}}]}

    result = run_plan(kit_dir, kit_env, tmp_path, plan, "--vars", str(evidence / "vars.json"))

    assert result.returncode == 1
    assert "NO_SUCH_VARIABLE_F0" in result.stdout + result.stderr
    assert stub.requests == []


def test_default_base_uses_the_port_variable(kit_dir, kit_env, tmp_path, evidence, stub):
    port = stub.base.split(":")[-1].split("/")[0]
    plan = {"steps": [{"op": "create", "body": {}}]}

    result = run_plan(kit_dir, dict(kit_env, ORGANON_PORT=port), tmp_path, plan, "--vars", str(evidence / "vars.json"))

    assert result.returncode == 0, result.stdout + result.stderr
    assert stub.requests[0][0] == "/api/v1/create"
