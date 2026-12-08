import atexit
import json
import os
import sys
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import TextIO

HEALTH_METHOD = "health"
INGEST_METHOD = "ingest"
MANIFEST_FILE_NAME = "plugin.json"

Params = dict[str, object]
Handler = Callable[[Params], object]

_handlers: dict[str, Handler] = {}
_loop_state = {"scheduled": False, "ran": False}
_request: dict[str, object] = {"id": None}
_protocol: list[TextIO] = []


class WorkerMethodError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def register(method: str, fn: Handler) -> None:
    _handlers[method] = fn
    if not _loop_state["scheduled"]:
        _loop_state["scheduled"] = True
        atexit.register(_run_once)


def report_progress(done: int, total: int) -> None:
    if _protocol:
        _send({"id": _request["id"], "progress": {"done": done, "total": total}})


def run() -> None:
    _loop_state["ran"] = True
    _protocol.append(sys.stdout)
    sys.stdout = sys.stderr
    for raw in sys.stdin:
        if raw.strip():
            _send(_reply_to(raw))


def _send(message: dict[str, object]) -> None:
    _protocol[0].write(json.dumps(message, ensure_ascii=False) + "\n")
    _protocol[0].flush()


def _run_once() -> None:
    if not _loop_state["ran"]:
        run()


def _reply_to(raw: str) -> dict[str, object]:
    try:
        request = json.loads(raw)
    except json.JSONDecodeError as error:
        return _error_reply(None, "bad_request", f"request is not JSON: {error}")
    if not isinstance(request, dict):
        return _error_reply(None, "bad_request", "request is not a JSON object")
    request_id = _request["id"] = request.get("id")
    params = request.get("params") or {}
    try:
        return {"id": request_id, "result": _dispatch(str(request.get("method")), params)}
    except WorkerMethodError as error:
        return _error_reply(request_id, error.code, error.message)
    except Exception as error:
        traceback.print_exc(file=sys.stderr)
        return _error_reply(request_id, "method_failed", f"{type(error).__name__}: {error}")


def _dispatch(method: str, params: Params) -> object:
    if method == HEALTH_METHOD:
        return {"status": "ok"}
    if method not in _handlers:
        raise WorkerMethodError("unknown_method", f"no method {method}")
    result = _handlers[method](params)
    if method == INGEST_METHOD:
        return _write_ingest_lines(result, Path(str(params["out_path"])))
    return result


def _write_ingest_lines(lines: object, out_path: Path) -> dict[str, object]:
    if not isinstance(lines, list):
        raise WorkerMethodError("bad_ingest_result", "ingest must return a list of output lines")
    with out_path.open("w", encoding="utf-8") as out:
        for line in lines:
            out.write(json.dumps(line, ensure_ascii=False) + "\n")
    return {"lines": len(lines), "ingestor_version": _plugin_version()}


def _plugin_version() -> str:
    manifest = Path(os.environ.get("ORGANON_PLUGIN_DIR", ".")) / MANIFEST_FILE_NAME
    try:
        return str(json.loads(manifest.read_text(encoding="utf-8")).get("version", ""))
    except (OSError, json.JSONDecodeError):
        return ""


def _error_reply(request_id: object, code: str, message: str) -> dict[str, object]:
    return {"id": request_id, "error": {"code": code, "message": message}}
