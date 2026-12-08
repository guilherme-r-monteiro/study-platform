import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

EXAMPLE = Path(__file__).resolve().parents[3] / "plugin-kit" / "examples" / "circuit-board"
TOLERANCE = 1e-6
SOLVER_FIXTURES = sorted((EXAMPLE / "fixtures" / "solver").glob("*.json"))


def _solver() -> ModuleType:
    spec = importlib.util.spec_from_file_location("circuit_board_solver", EXAMPLE / "worker" / "solver.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _part(part_id: str, kind: str, value: str) -> dict:
    return {"id": part_id, "type": kind, "value": value, "pins": [f"{part_id}.a", f"{part_id}.b"], "x": 0, "y": 0}


def _series(battery: str, *others: dict) -> dict:
    parts = [_part("b1", "battery", battery), *others]
    chain = ["b1.a", *[pin for part in others for pin in part["pins"]], "b1.b"]
    return {"parts": parts, "wires": [{"from": chain[i], "to": chain[i + 1]} for i in range(0, len(chain), 2)]}


@pytest.mark.parametrize("path", SOLVER_FIXTURES, ids=lambda path: path.stem)
def test_python_solver_matches_fixtures(path: Path) -> None:
    fixture = json.loads(path.read_text(encoding="utf-8"))
    state = json.loads((EXAMPLE / "fixtures" / "states" / fixture["state"]).read_text(encoding="utf-8"))
    probes = _solver().solve(state)
    assert probes.keys() == fixture["probes"].keys()
    for part, expected in fixture["probes"].items():
        for quantity in ("volts", "amperes"):
            assert abs(probes[part][quantity] - expected[quantity]) <= TOLERANCE, (part, quantity)


def test_four_solver_cases() -> None:
    assert [path.stem for path in SOLVER_FIXTURES] == ["correct", "no-resistor", "open", "start"]


def test_led_off_below_forward_voltage() -> None:
    probes = _solver().solve(_series("1.5 V", _part("d1", "led", "red")))
    assert probes["d1"]["amperes"] == 0.0


def test_series_resistor_limits_led_current() -> None:
    probes = _solver().solve(_series("9 V", _part("r1", "resistor", "1 kohm"), _part("d1", "led", "green")))
    assert abs(probes["d1"]["amperes"] - (9.0 - 2.1) / 1010.0) <= TOLERANCE
    assert abs(probes["r1"]["amperes"] - probes["d1"]["amperes"]) <= TOLERANCE


def test_short_circuit_has_no_solution() -> None:
    solver = _solver()
    shorted = {"parts": [_part("b1", "battery", "9 V")], "wires": [{"from": "b1.a", "to": "b1.b"}]}
    with pytest.raises(solver.ShortCircuit):
        solver.solve(shorted)


@pytest.mark.parametrize(("text", "ohms"), [("470 ohm", 470.0), ("1 kohm", 1000.0), ("4.7 kohm", 4700.0), ("1 Mohm", 1000000.0)])
def test_resistor_values(text: str, ohms: float) -> None:
    assert _solver().parse_ohms(text) == ohms
