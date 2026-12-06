import pytest

from organon.engine.grade.state_checks import StateCheck, run_state_check

STATE = {"parts": [{"type": "led"}, {"type": "resistor"}, {"type": "led"}], "probes": {"d1": {"current": 0.012}}, "flag": True, "n": 1}


def test_missing_path_is_false() -> None:
    assert not run_state_check(StateCheck.state_field_range, {"path": "probes.d2.current", "min": 0, "max": 1}, STATE)
    assert not run_state_check(StateCheck.state_field_equals, {"path": "parts[9].type", "value": "led"}, STATE)
    assert not run_state_check(StateCheck.state_count_where, {"path": "nothing", "field": "type", "value": "led", "min": 0, "max": 9}, STATE)


def test_range_includes_edges_and_needs_a_number() -> None:
    assert run_state_check(StateCheck.state_field_range, {"path": "probes.d1.current", "min": 0.005, "max": 0.02}, STATE)
    assert run_state_check(StateCheck.state_field_range, {"path": "n", "min": 1, "max": 1}, STATE)
    assert not run_state_check(StateCheck.state_field_range, {"path": "probes.d1.current", "min": 0.02, "max": 1}, STATE)
    assert not run_state_check(StateCheck.state_field_range, {"path": "flag", "min": 0, "max": 2}, STATE)


def test_equals_is_strict_about_types() -> None:
    assert run_state_check(StateCheck.state_field_equals, {"path": "parts[1].type", "value": "resistor"}, STATE)
    assert not run_state_check(StateCheck.state_field_equals, {"path": "n", "value": True}, STATE)
    assert not run_state_check(StateCheck.state_field_equals, {"path": "n", "value": "1"}, STATE)


def test_count_where() -> None:
    params = {"path": "parts", "field": "type", "value": "led", "min": 2, "max": 2}
    assert run_state_check(StateCheck.state_count_where, params, STATE)
    assert not run_state_check(StateCheck.state_count_where, params | {"min": 3, "max": 3}, STATE)


def test_malformed_params_raise() -> None:
    with pytest.raises(ValueError):
        run_state_check(StateCheck.state_field_range, {"path": "n"}, STATE)
