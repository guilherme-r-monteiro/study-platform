import ctypes
import logging
import sys
import threading
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass, field
from enum import StrEnum
from functools import partial
from pathlib import Path
from subprocess import Popen

from pydantic import JsonValue

from organon.errors import Conflict, ErrorCode, NotFound, OrganonError
from organon.kit.manifest import Manifest, load_manifest
from organon.plugins.index_file import IndexEntry, PluginIndex, PluginOrigin, PluginState
from organon.plugins.services import DOCLING_SERVICE, WHISPER_SERVICE
from organon.plugins.worker_process import Reply, WorkerProcess
from organon.settings import load_settings

MEMORY_LIMIT_BYTES = 1024**3
MODEL_MEMORY_LIMIT_BYTES = 16 * 1024**3
MODEL_INGEST_TIMEOUT_S = 12 * 3600.0
LARGE_MODEL_SERVICES = frozenset({WHISPER_SERVICE, DOCLING_SERVICE})
JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x100
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
BROKEN_WORKER_CODES = frozenset({ErrorCode.WORKER_TIMEOUT, ErrorCode.WORKER_EXITED, ErrorCode.WORKER_BAD_REPLY})

logger = logging.getLogger(__name__)


class WorkerMethod(StrEnum):
    HEALTH = "health"
    INGEST = "ingest"
    GRADE = "grade"
    CHECK = "check"
    AUDIO_GRADE = "audio_grade"


DEFAULT_TIMEOUTS_S: dict[WorkerMethod, float] = {
    WorkerMethod.HEALTH: 5.0,
    WorkerMethod.GRADE: 10.0,
    WorkerMethod.CHECK: 10.0,
    WorkerMethod.INGEST: 600.0,
    WorkerMethod.AUDIO_GRADE: 600.0,
}


def _runs_large_model(entry: IndexEntry, manifest: Manifest) -> bool:
    needs = manifest.data.get("needs")
    services = needs.get("services") if isinstance(needs, dict) else None
    return entry.origin == PluginOrigin.BUILTIN and isinstance(services, list) and not LARGE_MODEL_SERVICES.isdisjoint(services)


def _timeout_for(method: WorkerMethod, large_model: bool) -> float:
    if large_model and method == WorkerMethod.INGEST:
        return MODEL_INGEST_TIMEOUT_S
    return DEFAULT_TIMEOUTS_S[method]


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BasicLimits),
        ("IoInfo", ctypes.c_uint64 * 6),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


def _assign_memory_job(limit: int, process: "Popen[str]") -> None:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    job = wintypes.HANDLE(kernel32.CreateJobObjectW(None, None))
    limits = _ExtendedLimits()
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_PROCESS_MEMORY
    limits.ProcessMemoryLimit = limit
    configured = kernel32.SetInformationJobObject(
        job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION, ctypes.byref(limits), ctypes.sizeof(limits)
    )
    if not (configured and kernel32.AssignProcessToJobObject(job, wintypes.HANDLE(int(process._handle)))):
        process.kill()
        raise ctypes.WinError(ctypes.get_last_error())


def _limit_address_space(limit: int) -> Callable[[], None]:
    import resource

    hard = resource.getrlimit(resource.RLIMIT_AS)[1]
    bounded = limit if hard == resource.RLIM_INFINITY else min(limit, hard)
    return partial(resource.setrlimit, resource.RLIMIT_AS, (bounded, bounded))


def start_limited(folder: Path, entry: str, limit: int) -> WorkerProcess:
    if sys.platform == "win32":
        return WorkerProcess(folder, entry, on_start=partial(_assign_memory_job, limit))
    return WorkerProcess(folder, entry, preexec_fn=_limit_address_space(limit))


@dataclass
class _Slot:
    lock: threading.Lock = field(default_factory=threading.Lock)
    worker: WorkerProcess | None = None

    def discard(self) -> None:
        if self.worker is not None:
            self.worker.close()
            self.worker = None


class WorkerPool:
    def __init__(self, index: PluginIndex, memory_limit_bytes: int = MEMORY_LIMIT_BYTES) -> None:
        self._index = index
        self._memory_limit_bytes = memory_limit_bytes
        self._slots: dict[Path, _Slot] = {}
        self._slots_lock = threading.Lock()

    def call(
        self, plugin_id: str, version: str, method: str, params: dict[str, JsonValue], timeout_s: float | None = None
    ) -> Reply:
        entry = self._confirmed(plugin_id, version)
        folder = self._index.folder(entry)
        with self._slots_lock:
            slot = self._slots.setdefault(folder, _Slot())
        large_model = _runs_large_model(entry, load_manifest(folder))
        limit_s = timeout_s if timeout_s is not None else _timeout_for(WorkerMethod(method), large_model)
        with slot.lock:
            if slot.worker is None or not slot.worker.running:
                slot.discard()
                slot.worker = self._start(folder, plugin_id, large_model)
            try:
                return slot.worker.call(method, params, limit_s)
            except OrganonError as error:
                context = {"plugin_id": plugin_id, "version": version, "method": method, "code": error.code}
                logger.warning("plugin worker call failed: %s", context)
                if error.code in BROKEN_WORKER_CODES:
                    slot.discard()
                raise

    def close(self) -> None:
        with self._slots_lock:
            slots = list(self._slots.values())
        for slot in slots:
            with slot.lock:
                slot.discard()

    def _confirmed(self, plugin_id: str, version: str) -> IndexEntry:
        entry = self._index.find(plugin_id, version)
        if entry is None:
            raise NotFound(ErrorCode.UNKNOWN_PLUGIN, f"no plugin {plugin_id} {version}")
        if entry.state != PluginState.CONFIRMED:
            raise Conflict(ErrorCode.PLUGIN_NOT_CONFIRMED, f"{plugin_id} {version} is not confirmed")
        return entry

    def _start(self, folder: Path, plugin_id: str, large_model: bool) -> WorkerProcess:
        entry = load_manifest(folder).worker
        if entry is None:
            raise NotFound(ErrorCode.UNKNOWN_PLUGIN, f"{plugin_id} has no server part")
        limit = MODEL_MEMORY_LIMIT_BYTES if large_model else self._memory_limit_bytes
        return start_limited(folder, entry, limit)


_pools: dict[Path, WorkerPool] = {}
_pools_lock = threading.Lock()


def pool_for(home: Path) -> WorkerPool:
    with _pools_lock:
        return _pools.setdefault(home, WorkerPool(PluginIndex(home)))


def close_pool(home: Path) -> None:
    with _pools_lock:
        pool = _pools.pop(home, None)
    if pool is not None:
        pool.close()


def call(plugin_id: str, method: str, params: dict[str, JsonValue], timeout_s: float | None = None) -> Reply:
    home = load_settings().home
    confirmed = [e for e in PluginIndex(home).versions(plugin_id) if e.state == PluginState.CONFIRMED]
    if not confirmed:
        raise NotFound(ErrorCode.UNKNOWN_PLUGIN, f"no confirmed plugin {plugin_id}")
    return pool_for(home).call(plugin_id, confirmed[-1].version, method, params, timeout_s)
