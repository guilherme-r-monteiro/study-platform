import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[3] / "organon" / "web" / "static"
FIRST_ITEM_MODULES = ["js/main.js", "js/today-start.js", "js/sections/today.js", "js/item-view.js"]
ENTRY_SCRIPTS = {"js/main.js", "js/today-start.js"}
STATIC_IMPORT = re.compile(r"""^\s*(?:import|export)\s[^'"]*?from\s+["']([^"']+)["']""", re.MULTILINE)
PRELOAD = re.compile(r'<link rel="modulepreload" href="([^"]+)"')


def _imports(module: str) -> list[str]:
    folder = Path(module).parent
    text = (STATIC / module).read_text(encoding="utf-8")
    return [(folder / target).as_posix() for target in STATIC_IMPORT.findall(text)]


def _normalized(module: str) -> str:
    return (STATIC / module).resolve().relative_to(STATIC.resolve()).as_posix()


def _reachable(starts: list[str]) -> set[str]:
    pending = list(starts)
    found: set[str] = set()
    while pending:
        module = _normalized(pending.pop())
        if module not in found:
            found = found | {module}
            pending = [*pending, *_imports(module)]
    return found


def test_every_module_of_the_first_item_is_preloaded() -> None:
    preloaded = set(PRELOAD.findall((STATIC / "index.html").read_text(encoding="utf-8")))
    assert _reachable(FIRST_ITEM_MODULES) - ENTRY_SCRIPTS - preloaded == set()
