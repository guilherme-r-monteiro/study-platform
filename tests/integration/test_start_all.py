import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest

from organon import cli
from organon.settings import LOOPBACK_HOST, Settings
from tests.integration.ports import free_port

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
STUB = [sys.executable, str(Path(__file__).with_name("legacy_stub.py"))]
STOP_LIMIT_SECONDS = 10
START_LIMIT_SECONDS = 30
PROBE_ADDRESS = ("192.0.2.1", 9)


class Running:
    def __init__(self, settings: Settings, legacy_port: int, pid_file: Path) -> None:
        self.settings = settings
        self.legacy_port = legacy_port
        self.pid_file = pid_file
        self.exit_code: int | None = None
        self.thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        self.exit_code = cli.run_start_all(self.settings, self.legacy_port, STUB, open_browser=False)

    def wait_healthy(self) -> None:
        deadline = time.monotonic() + START_LIMIT_SECONDS
        url = f"http://{LOOPBACK_HOST}:{self.settings.port}/api/v1/health"
        while time.monotonic() < deadline:
            try:
                if httpx.get(url, timeout=1).status_code == 200:
                    return
            except httpx.HTTPError:
                time.sleep(0.2)
        raise AssertionError("organon did not become healthy")

    def kill_child(self) -> None:
        os.kill(int(self.pid_file.read_text()), signal.SIGTERM)


def outbound_address() -> str | None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(PROBE_ADDRESS)
        except OSError:
            return None
        address = str(probe.getsockname()[0])
    return None if address.startswith("127.") else address


def refuses_connection(address: str, port: int) -> bool:
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex((address, port)) != 0


@pytest.fixture
def running(settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Running:
    pid_file = tmp_path / "stub.pid"
    monkeypatch.setenv("STUB_PID_FILE", str(pid_file))
    started = Running(settings.model_copy(update={"port": free_port()}), free_port(), pid_file)
    started.thread.start()
    started.wait_healthy()
    return started


def test_both_servers_on_loopback(running: Running) -> None:
    organon = f"http://{LOOPBACK_HOST}:{running.settings.port}"
    legacy = f"http://{LOOPBACK_HOST}:{running.legacy_port}"
    assert httpx.get(f"{organon}/api/v1/health").json() == {"status": "ok", "legacy": True}
    assert httpx.get(f"{legacy}/api/info").status_code == 200
    assert httpx.get(f"{organon}/legacy/api/info").status_code == 200
    outside = outbound_address()
    if outside is not None:
        assert refuses_connection(outside, running.settings.port)
        assert refuses_connection(outside, running.legacy_port)
    running.kill_child()
    running.thread.join(STOP_LIMIT_SECONDS)


def test_stop_of_one_stops_both(running: Running) -> None:
    running.kill_child()
    running.thread.join(STOP_LIMIT_SECONDS)
    assert not running.thread.is_alive()
    assert running.exit_code not in (None, 0)
    with pytest.raises(httpx.HTTPError):
        httpx.get(f"http://{LOOPBACK_HOST}:{running.settings.port}/api/v1/health", timeout=1)


def test_previous_start_file_unchanged() -> None:
    committed = subprocess.run(
        ["git", "show", "HEAD:plataforma.bat"], cwd=REPOSITORY_ROOT, capture_output=True, check=True
    ).stdout
    assert (REPOSITORY_ROOT / "plataforma-anterior.bat").read_bytes() == committed
