import json
import sys
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from solver import LED_LIT_AMPERES, ShortCircuit, solve

Probes = dict[str, dict[str, float]]
QUANTITY_UNITS = {"volts": ("V", 1.0), "amperes": ("mA", 1000.0)}


class CheckFailed(Exception):
    pass


def _number(params: dict, name: str) -> float:
    value = params.get(name)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise CheckFailed(f"parameter {name} is not a number")
    return float(value)


def _probe(probes: Probes | None, part: str, problem: str) -> dict[str, float]:
    if probes is None:
        raise CheckFailed(problem)
    if part not in probes:
        raise CheckFailed(f"there is no part {part}")
    return probes[part]


def _show(quantity: str, value: float) -> str:
    unit, scale = QUANTITY_UNITS[quantity]
    return f"{value * scale:.1f} {unit}"


def led_lit(state: dict, probes: Probes | None, problem: str, params: dict) -> tuple[bool, str]:
    part = str(params.get("part"))
    amperes = _probe(probes, part, problem)["amperes"]
    if amperes >= LED_LIT_AMPERES:
        return True, f"LED {part} is lit at {_show('amperes', amperes)}"
    return False, f"LED {part} is not lit: {_show('amperes', amperes)}, it needs 1.0 mA or more"


def probe_in_range(state: dict, probes: Probes | None, problem: str, params: dict) -> tuple[bool, str]:
    part, quantity = str(params.get("probe")), str(params.get("quantity"))
    if quantity not in QUANTITY_UNITS:
        raise CheckFailed(f"quantity {quantity} is not volts or amperes")
    low, high = _number(params, "min"), _number(params, "max")
    value = _probe(probes, part, problem)[quantity]
    passed = low <= value <= high
    verdict = "in" if passed else "not in"
    return passed, f"{part} {quantity} is {_show(quantity, value)}, {verdict} {_show(quantity, low)} to {_show(quantity, high)}"


def part_count(state: dict, probes: Probes | None, problem: str, params: dict) -> tuple[bool, str]:
    kind = str(params.get("type"))
    low, high = _number(params, "min"), _number(params, "max")
    count = sum(1 for part in state["parts"] if part["type"] == kind)
    passed = low <= count <= high
    verdict = "in" if passed else "not in"
    return passed, f"{count} parts of type {kind}, {verdict} {low:g} to {high:g}"


CHECKS: dict[str, Callable[[dict, Probes | None, str, dict], tuple[bool, str]]] = {
    "led_lit": led_lit,
    "probe_in_range": probe_in_range,
    "part_count": part_count,
}


def computed_probes(state: dict) -> tuple[Probes | None, str]:
    try:
        return solve(state), ""
    except (ShortCircuit, ValueError) as error:
        return None, str(error)


def run_check(state: dict, probes: Probes | None, problem: str, check: str, params: dict) -> dict:
    if check not in CHECKS:
        return {"check": check, "passed": False, "message": f"unknown check {check}"}
    try:
        passed, message = CHECKS[check](state, probes, problem, params)
    except CheckFailed as error:
        return {"check": check, "passed": False, "message": f"{check}: {error}"}
    return {"check": check, "passed": passed, "message": message}


def check(params: dict) -> dict:
    state = params["state"]
    probes, problem = computed_probes(state)
    if "checks" not in params:
        outcome = run_check(state, probes, problem, str(params.get("check")), params.get("params") or {})
        return {"passed": outcome["passed"], "message": outcome["message"]}
    results = [
        run_check(state, probes, problem, str(spec.get("check")), {k: v for k, v in spec.items() if k != "check"})
        for spec in params["checks"]
    ]
    return {"results": results, "computed": probes or {}}


METHODS: dict[str, Callable[[dict], dict]] = {"health": lambda params: {"status": "ok"}, "check": check}


def reply(raw: str) -> dict:
    try:
        request = json.loads(raw)
    except json.JSONDecodeError as error:
        return {"id": None, "error": {"code": "bad_request", "message": f"request is not JSON: {error}"}}
    request_id = request.get("id") if isinstance(request, dict) else None
    method = request.get("method") if isinstance(request, dict) else None
    if method not in METHODS:
        return {"id": request_id, "error": {"code": "unknown_method", "message": f"no method {method}"}}
    try:
        return {"id": request_id, "result": METHODS[method](request.get("params") or {})}
    except (KeyError, TypeError, AttributeError) as error:
        return {"id": request_id, "error": {"code": "bad_request", "message": f"{type(error).__name__}: {error}"}}


def main() -> None:
    for raw in sys.stdin:
        if raw.strip():
            sys.stdout.write(json.dumps(reply(raw)) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
