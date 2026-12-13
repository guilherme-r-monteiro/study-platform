import pytest

from organon.items.variants import TemplateError, make_params, new_variant, render_variant

TEMPLATE = {
    "params": {
        "a": {"kind": "int", "min": 2, "max": 99},
        "b": {"kind": "int", "min": 2, "max": 99},
        "unit": {"kind": "choice", "values": ["m", "km"]},
        "r": {"kind": "float", "min": 0.5, "max": 2.5, "step": 0.5},
    }
}


def test_same_seed_same_params() -> None:
    assert make_params(TEMPLATE, "i-1:1") == make_params(TEMPLATE, "i-1:1")


def test_param_kinds_stay_in_range() -> None:
    for seed in range(50):
        params = make_params(TEMPLATE, str(seed))
        assert 2 <= params["a"] <= 99 and isinstance(params["a"], int)
        assert params["unit"] in {"m", "km"}
        assert params["r"] in {0.5, 1.0, 1.5, 2.0, 2.5}


def test_new_values_each_review() -> None:
    first = new_variant("i-1", 1, TEMPLATE, None)
    second = new_variant("i-1", 2, TEMPLATE, first)
    assert first != second


def test_previous_values_are_not_repeated_when_the_seed_collides() -> None:
    narrow = {"params": {"a": {"kind": "int", "min": 1, "max": 2}}}
    first = new_variant("i-1", 1, narrow, None)
    for review_no in range(2, 12):
        following = new_variant("i-1", review_no, narrow, first)
        assert following != first
        first = following


def test_expression_evaluated() -> None:
    assert render_variant("{{= a*b}}", {"a": 3, "b": 4}) == 12


def test_text_placeholders_and_nested_objects() -> None:
    rendered = render_variant({"p": ["{{a}} plus {{b}} is {{= a+b}}"], "n": 5}, {"a": 3, "b": 4})
    assert rendered == {"p": ["3 plus 4 is 7"], "n": 5}


def test_float_and_round() -> None:
    assert render_variant("{{= round(a / 3, 2)}}", {"a": 1}) == 0.33
    assert render_variant("{{r}} {{unit}}", {"r": 1.5, "unit": "km"}) == "1.5 km"


def test_input_object_is_not_changed() -> None:
    source = {"p": "{{a}}"}
    render_variant(source, {"a": 1})
    assert source == {"p": "{{a}}"}


@pytest.mark.parametrize(
    "expression",
    [
        "{{= __import__('os')}}",
        "{{= a.real}}",
        "{{= [a]}}",
        "{{= a if a else 1}}",
        "{{= abs(a)}}",
        "{{= 9 ** 9 ** 9}}",
        "{{= a / 0}}",
        "{{= zz}}",
        "{{= unit}}",
        "{{= a +}}",
    ],
)
def test_unsafe_expression_rejected(expression: str) -> None:
    with pytest.raises(TemplateError):
        render_variant(expression, {"a": 1, "unit": "m"})


def test_unknown_placeholder_rejected() -> None:
    with pytest.raises(TemplateError):
        render_variant("{{zz}}", {"a": 1})
