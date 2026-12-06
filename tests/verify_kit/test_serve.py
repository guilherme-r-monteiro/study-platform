import socket
import subprocess
import urllib.request
from pathlib import Path


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def serve(kit_dir: Path, env: dict[str, str], action: str) -> subprocess.CompletedProcess:
    return subprocess.run([str(kit_dir / "serve.sh"), action], env=env, capture_output=True, text=True, check=False)


def test_start_waits_for_health_and_stop_ends_the_server(kit_dir, kit_env, tmp_path, evidence):
    port = free_port()
    (tmp_path / "stub" / "api" / "v1").mkdir(parents=True)
    (tmp_path / "stub" / "api" / "v1" / "health").write_text('{"status": "ok"}')
    env = dict(kit_env, SERVE_CMD=f"python3 -m http.server {port} --bind 127.0.0.1 --directory {tmp_path / 'stub'}",
               HEALTH_URL=f"http://127.0.0.1:{port}/api/v1/health")

    assert serve(kit_dir, env, "start").returncode == 0
    assert urllib.request.urlopen(env["HEALTH_URL"]).status == 200
    assert serve(kit_dir, env, "stop").returncode == 0

    assert (evidence / "server.log").exists()
    assert not (tmp_path / "server.pid").exists()
    try:
        urllib.request.urlopen(env["HEALTH_URL"], timeout=2)
        raise AssertionError("server still answers")
    except OSError:
        pass


def test_start_fails_when_the_command_dies(kit_dir, kit_env):
    env = dict(kit_env, SERVE_CMD="false", HEALTH_URL=f"http://127.0.0.1:{free_port()}/health")

    assert serve(kit_dir, env, "start").returncode == 1
