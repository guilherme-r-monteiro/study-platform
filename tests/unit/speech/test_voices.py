import pytest

from organon.errors import Invalid
from organon.speech.voices import DEFAULT_VOICES, resolve_voice


def test_path_voice_wins_over_default() -> None:
    assert resolve_voice("em_alex", "es") == "em_alex"
    assert resolve_voice(None, "es") == DEFAULT_VOICES["es"] == "ef_dora"


def test_region_tag_uses_the_primary_language() -> None:
    assert resolve_voice(None, "pt-BR") == "pf_dora"


def test_unknown_language_is_a_typed_error() -> None:
    with pytest.raises(Invalid) as raised:
        resolve_voice(None, "xx")
    assert raised.value.code == "voice_not_available"
