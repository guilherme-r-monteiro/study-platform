import json
import os
import queue
import subprocess
import sys
import threading
import time
from collections import deque
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

from pydantic import JsonValue

from organon.errors import STATUS_INTERNAL, ErrorCode, OrganonError

ALLOWED_ENV_KEYS = frozenset({"PATH", "SYSTEMROOT", "PYTHONIOENCODING", "ORGANON_PLUGIN_DIR"})
CLOSE_WAIT_S = 2.0
MAX_CALL_S = 12 * 3600.0
STDERR_TAIL_LINES = 20
WINDOWS_ONLY_KEYS = ("SYSTEMROOT",)

Reply = dict[str, JsonValue]


class WorkerTimeout(OrganonError):
    def __init__(self, method: str, timeout_s: float) -> None:
        super().__init__(ErrorCode.WORKER_TIMEOUT, f"worker method {method} gave no reply in {timeout_s} s", None, STATUS_INTERNAL)


class WorkerError(OrganonError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(code, message, None, STATUS_INTERNAL)


def worker_environment(plugin_dir: Path) -> dict[str, str]:
    base = {"PATH": os.environ.get("PATH", os.defpath), "PYTHONIOENCODING": "utf-8", "ORGANON_PLUGIN_DIR": str(plugin_dir)}
    return base | {key: os.environ[key] for key in WINDOWS_ONLY_KEYS if key in os.environ}


class WorkerProcess:
    def __init__(
        self,
        plugin_dir: Path,
        entry: str,
        preexec_fn: Callable[[], None] | None = None,
        on_start: Callable[["subprocess.Popen[str]"], None] | None = None,
    ) -> None:
        self._process = subprocess.Popen(
            [sys.executable, "-I", "-B", entry],
            cwd=plugin_dir,
            env=worker_environment(plugin_dir.resolve()),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            preexec_fn=preexec_fn,
        )
        if on_start:
            on_start(self._process)
        self._replies: queue.Queue[str | None] = queue.Queue()
        self._stderr_tail: deque[str] = deque(maxlen=STDERR_TAIL_LINES)
        self._next_id = 0
        threading.Thread(target=self._read_replies, daemon=True).start()
        threading.Thread(target=self._read_stderr, daemon=True).start()

    @property
    def running(self) -> bool:
        return self._process.poll() is None

    def call(self, method: str, params: dict[str, JsonValue], timeout_s: float) -> Reply:
        self._next_id += 1
        request_id = self._next_id
        self._send({"id": request_id, "method": method, "params": params})
        started = time.monotonic()
        deadline = started + timeout_s
        ceiling = started + max(timeout_s, MAX_CALL_S)
        done = 0
        while True:
            reply = self._next_reply(method, timeout_s, deadline)
            if reply.get("id") != request_id:
                continue
            if "progress" not in reply:
                return _result_of(reply)
            step = _done_of(reply)
            if step > done:
                done = step
                deadline = min(time.monotonic() + timeout_s, ceiling)

    def close(self) -> bool:
        if self._process.stdin is not None and not self._process.stdin.closed:
            with suppress(OSError):
                self._process.stdin.close()
        try:
            self._process.wait(CLOSE_WAIT_S)
        except subprocess.TimeoutExpired:
            self._kill()
            return False
        return True

    def _send(self, request: dict[str, JsonValue]) -> None:
        stdin = self._process.stdin
        try:
            if stdin is None:
                raise BrokenPipeError
            stdin.write(json.dumps(request) + "\n")
            stdin.flush()
        except OSError as error:
            raise WorkerError(ErrorCode.WORKER_EXITED, f"worker does not take requests: {self._stderr_text()}") from error

    def _next_reply(self, method: str, timeout_s: float, deadline: float) -> Reply:
        try:
            line = self._replies.get(timeout=max(deadline - time.monotonic(), 0.0))
        except queue.Empty as error:
            self._kill()
            raise WorkerTimeout(method, timeout_s) from error
        if line is None:
            raise WorkerError(ErrorCode.WORKER_EXITED, f"worker stopped: {self._stderr_text()}")
        return _parse_reply(line)

    def _kill(self) -> None:
        self._process.kill()
        self._process.wait()

    def _read_replies(self) -> None:
        if self._process.stdout is not None:
            for line in self._process.stdout:
                self._replies.put(line)
        self._replies.put(None)

    def _read_stderr(self) -> None:
        if self._process.stderr is not None:
            for line in self._process.stderr:
                self._stderr_tail.append(line.rstrip())

    def _stderr_text(self) -> str:
        return " | ".join(self._stderr_tail) or "no output on standard error"


def _parse_reply(line: str) -> Reply:
    try:
        reply = json.loads(line)
    except json.JSONDecodeError as error:
        raise WorkerError(ErrorCode.WORKER_BAD_REPLY, f"reply is not JSON: {line[:200]}") from error
    if not isinstance(reply, dict):
        raise WorkerError(ErrorCode.WORKER_BAD_REPLY, "reply is not a JSON object")
    return reply


def _done_of(reply: Reply) -> int:
    progress = reply["progress"]
    done = progress.get("done") if isinstance(progress, dict) else None
    if not isinstance(done, int):
        raise WorkerError(ErrorCode.WORKER_BAD_REPLY, "progress has no integer done")
    return done


def _result_of(reply: Reply) -> Reply:
    error = reply.get("error")
    if isinstance(error, dict):
        raise WorkerError(str(error.get("code", "worker_error")), str(error.get("message", "")))
    result = reply.get("result")
    if not isinstance(result, dict):
        raise WorkerError(ErrorCode.WORKER_BAD_REPLY, "reply has no result object")
    return result
