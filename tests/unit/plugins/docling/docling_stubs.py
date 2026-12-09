import importlib.util
import json
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType, SimpleNamespace

from organon.plugins.index_file import BUILTIN_FOLDER, REPOSITORY_ROOT

PLUGIN = REPOSITORY_ROOT / BUILTIN_FOLDER / "pdf-docling"
PAGE_HEIGHT = 842.0
IMAGE_BYTES = b"png"


def load_worker_module(name: str) -> ModuleType:
    worker = str(PLUGIN / "worker")
    if worker not in sys.path:
        sys.path.append(worker)
    spec = importlib.util.spec_from_file_location(f"docling_plugin_{name}", PLUGIN / "worker" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _bbox(region: list[float]) -> SimpleNamespace:
    left, top, right, bottom = region
    box = SimpleNamespace(l=left, t=top, r=right, b=bottom)
    box.to_top_left_origin = lambda page_height: box
    return box


def _image() -> SimpleNamespace:
    return SimpleNamespace(save=lambda path: Path(path).write_bytes(IMAGE_BYTES))


def stub_item(spec: dict) -> SimpleNamespace:
    region = spec.get("region", [72.0, 100.0, 500.0, 120.0])
    return SimpleNamespace(
        label=spec["label"],
        text=spec.get("text", ""),
        level=spec.get("level", 1),
        prov=[SimpleNamespace(page_no=spec["page"], bbox=_bbox(region))],
        parent=SimpleNamespace(cref=spec.get("parent", "#/body")),
        export_to_markdown=lambda document: spec["markdown"],
        caption_text=lambda document: spec.get("caption", ""),
        get_image=lambda document: _image(),
    )


def stub_document(items: list[dict], pages: int, inline_groups: tuple[str, ...] = ()) -> SimpleNamespace:
    built = [stub_item(spec) for spec in items]
    return SimpleNamespace(
        pages={n: SimpleNamespace(size=SimpleNamespace(height=PAGE_HEIGHT)) for n in range(1, pages + 1)},
        groups=[SimpleNamespace(label="inline", self_ref=ref) for ref in inline_groups],
        iterate_items=lambda: ((item, 1) for item in built),
    )
