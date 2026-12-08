import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Frame, Page, expect

from organon.kit.harness_server import HarnessMode, HarnessServer
from organon.kit.manifest import load_manifest

EXAMPLE = Path(__file__).resolve().parents[2] / "plugin-kit" / "examples" / "circuit-board"
FIXTURES = EXAMPLE / "fixtures"
TOLERANCE = 1e-6
SOLVE_SCRIPT = """async (states) => {
  const { solve } = await import("./solver.js");
  return states.map((state) => solve(state));
}"""
WIRING = ["b1.a", "r1.a", "r1.b", "d1.a", "d1.b", "b1.b"]


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@contextmanager
def _open(page: Page, fixture: str) -> Iterator[Frame]:
    with HarnessServer(load_manifest(EXAMPLE)) as server:
        page.goto(server.page_url(fixture, HarnessMode.FRAME))
        expect(page.get_by_test_id("harness-status")).to_have_text("ready")
        yield next(frame for frame in page.frames if frame != page.main_frame)


def test_js_solver_matches_fixtures(computer_page: Page) -> None:
    cases = [_read(path) for path in sorted((FIXTURES / "solver").glob("*.json"))]
    states = [_read(FIXTURES / "states" / case["state"]) for case in cases]
    with _open(computer_page, "fixtures/states/start.json") as frame:
        solved = frame.evaluate(SOLVE_SCRIPT, states)
    for case, probes in zip(cases, solved, strict=True):
        assert probes.keys() == case["probes"].keys()
        for part, expected in case["probes"].items():
            for quantity in ("volts", "amperes"):
                assert abs(probes[part][quantity] - expected[quantity]) <= TOLERANCE, (case["state"], part, quantity)


def test_round_trip(computer_page: Page) -> None:
    for name in ("start.json", "correct.json"):
        with _open(computer_page, f"fixtures/roundtrip/{name}") as _frame:
            assert computer_page.evaluate("() => window.harness.getState()") == _read(FIXTURES / "roundtrip" / name)


def test_wiring_lights_the_led(computer_page: Page) -> None:
    with _open(computer_page, "fixtures/states/start.json") as frame:
        frame.get_by_test_id("bin-resistor").click()
        for pin in WIRING:
            frame.get_by_test_id(f"pin-{pin}").click()
        expect(frame.get_by_test_id("led-d1-state")).to_have_text("lit")
        frame.get_by_test_id("cb-submit").click()
        output = computer_page.get_by_test_id("harness-output")
        expect(output).to_contain_text('"wires"')
        submitted = json.loads(output.inner_text())["state"]
        assert [part["id"] for part in submitted["parts"]] == ["b1", "d1", "r1"]
        assert abs(submitted["probes"]["d1"]["amperes"] - 0.015) <= TOLERANCE


def test_board_scrolls_inside_phone_frame(phone_page: Page) -> None:
    with _open(phone_page, "fixtures/states/correct.json") as frame:
        assert frame.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth")
        box = frame.get_by_test_id("board-box")
        assert box.evaluate("(element) => element.scrollWidth > element.clientWidth")
        assert phone_page.evaluate("() => document.documentElement.scrollWidth") <= 360
