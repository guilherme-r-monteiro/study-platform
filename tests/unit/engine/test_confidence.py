import pytest

from organon.engine.recorder import Confidence, InputContext, validate_confidence
from organon.errors import Invalid


def test_test_context_needs_confidence() -> None:
    with pytest.raises(Invalid) as raised:
        validate_confidence(InputContext.TEST, None)
    assert (raised.value.code, raised.value.field, raised.value.status) == ("confidence_required", "confidence", 422)


@pytest.mark.parametrize("context", [InputContext.REVIEW, InputContext.PRETEST, InputContext.PRACTICE])
def test_other_contexts_do_not_need_confidence(context: InputContext) -> None:
    validate_confidence(context, None)


def test_test_context_with_confidence_passes() -> None:
    validate_confidence(InputContext.TEST, Confidence.SURE)
