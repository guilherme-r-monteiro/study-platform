import json
import mimetypes
from hashlib import sha256
from pathlib import Path

from organon.kit import MANIFEST_FILE_NAME

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
BUILTIN_PLUGINS_DIR = REPOSITORY_ROOT / "plugins" / "builtin"
HOME_PLUGINS_FOLDER = "plugins"
PLUGIN_ROUTE_PREFIX = "/plugins"
TEST_PLUGIN_ID = "_test"
CODE_RUNNER_KIND = "code-runner"
TEST_KEY_LENGTH = 16
VERSIONED_CACHE = "public, max-age=31536000, immutable"
UNVERSIONED_CACHE = "no-store"
UNSAFE_SEGMENTS = frozenset({"", ".", ".."})
CSP_HEADER = "Content-Security-Policy"
HOST_PAGE_POLICY = "frame-src 'self'"
UNKNOWN_MEDIA_TYPE = "application/octet-stream"
SCRIPT_TYPE_MARKERS = ("javascript", "ecmascript", "jscript", "livescript")
WEBRTC_GUARD = (
    b'for(const name of["RTCPeerConnection","webkitRTCPeerConnection"])'
    b"if(name in globalThis)Object.defineProperty(globalThis,name,{value:undefined,writable:false,configurable:false});\n"
)

mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("application/wasm", ".wasm")


class TestPluginFolders:
    def __init__(self) -> None:
        self._folders: dict[str, Path] = {}

    def add(self, folder: Path) -> str:
        resolved = folder.resolve()
        key = sha256(str(resolved).encode("utf-8")).hexdigest()[:TEST_KEY_LENGTH]
        self._folders = {**self._folders, key: resolved}
        return key

    def get(self, key: str) -> Path | None:
        return self._folders.get(key)


def inside(root: Path, relative: str) -> Path | None:
    resolved_root = root.resolve()
    try:
        target = (resolved_root / relative).resolve()
    except (OSError, ValueError):
        return None
    return target if target.is_relative_to(resolved_root) else None


def _is_name(segment: str) -> bool:
    return segment not in UNSAFE_SEGMENTS and "/" not in segment and "\\" not in segment


def _manifest_field(folder: Path, field: str) -> str:
    try:
        data = json.loads((folder / MANIFEST_FILE_NAME).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return ""
    value = data.get(field) if isinstance(data, dict) else None
    return value if isinstance(value, str) else ""


def resolve_plugin_dir(plugin_id: str, version: str, home: Path) -> Path | None:
    if not (_is_name(plugin_id) and _is_name(version)):
        return None
    builtin = inside(BUILTIN_PLUGINS_DIR, plugin_id)
    if builtin is not None and _manifest_field(builtin, "version") == version:
        return builtin
    installed = inside(home / HOME_PLUGINS_FOLDER, f"{plugin_id}/{version}")
    return installed if installed is not None and installed.is_dir() else None


def plugin_file(folder: Path, relative: str) -> Path | None:
    target = inside(folder, relative)
    return target if target is not None and target.is_file() else None


def plugin_media_type(path: Path) -> str:
    return mimetypes.guess_type(str(path.resolve()))[0] or UNKNOWN_MEDIA_TYPE


def is_script(media_type: str) -> bool:
    return any(marker in media_type for marker in SCRIPT_TYPE_MARKERS)


def guarded_script(path: Path) -> bytes:
    return WEBRTC_GUARD + path.read_bytes()


def is_code_runner(folder: Path) -> bool:
    return _manifest_field(folder, "kind") == CODE_RUNNER_KIND


def plugin_base_path(plugin_id: str, version: str) -> str:
    return f"{PLUGIN_ROUTE_PREFIX}/{plugin_id}/{version}/"


def content_security_policy(base: str, runner: bool) -> str:
    script_sources = f"{base} 'wasm-unsafe-eval'" if runner else base
    return "; ".join(
        [
            "default-src 'none'",
            f"script-src {script_sources}",
            f"style-src {base} 'unsafe-inline'",
            f"img-src {base} data: blob:",
            f"media-src {base} blob:",
            f"font-src {base}",
            f"connect-src {base}",
            "worker-src blob:",
            "frame-ancestors 'self'",
            "base-uri 'none'",
            "form-action 'none'",
        ]
    )


def plugin_file_headers(base: str, runner: bool, versioned: bool) -> dict[str, str]:
    return {
        CSP_HEADER: content_security_policy(base, runner),
        "Access-Control-Allow-Origin": "*",
        "Cross-Origin-Resource-Policy": "cross-origin",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": VERSIONED_CACHE if versioned else UNVERSIONED_CACHE,
    }
