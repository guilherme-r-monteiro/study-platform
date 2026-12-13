from organon.speech.text_prep import to_speech_text

FENCED_AND_DISPLAY = "Antes\n\n```python\nprint('x')\n```\n\n$$x^2$$\n\nDespués"


def test_code_and_display_math_are_left_out() -> None:
    spoken = to_speech_text(FENCED_AND_DISPLAY)
    assert spoken == "Antes Después"


def test_markdown_marks_are_removed() -> None:
    assert to_speech_text("**hablé** [link](u)") == "hablé link"


def test_images_go_and_headings_lose_their_marks() -> None:
    assert to_speech_text("# Título\n\n![mapa](m.png) Texto") == "Título Texto"


def test_inline_math_keeps_its_text_without_commands() -> None:
    assert to_speech_text(r"Vale $\alpha + b$ siempre") == "Vale + b siempre"


def test_white_space_is_folded() -> None:
    assert to_speech_text("uno\n\n\n  dos \t tres") == "uno dos tres"


def test_only_code_gives_empty_text() -> None:
    assert to_speech_text("```\ncode\n```") == ""
