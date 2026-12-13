import re

FENCED_BLOCK = re.compile(r"(```|~~~).*?\1", re.DOTALL)
DISPLAY_MATH = re.compile(r"\$\$.*?\$\$", re.DOTALL)
INLINE_MATH = re.compile(r"\$([^$\n]+)\$")
MATH_COMMAND = re.compile(r"\\[A-Za-z]+")
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
LINE_MARK = re.compile(r"^[ \t]{0,3}(?:#{1,6}[ \t]*|>[ \t]?|[-*+][ \t]+)", re.MULTILINE)
EMPHASIS = re.compile(r"\*\*|__|\*|~~|`|(?<!\w)_|_(?!\w)")
WHITE_SPACE = re.compile(r"\s+")


def _inline_math_text(match: re.Match[str]) -> str:
    return MATH_COMMAND.sub("", match.group(1))


def to_speech_text(markdown: str) -> str:
    text = FENCED_BLOCK.sub(" ", markdown)
    text = DISPLAY_MATH.sub(" ", text)
    text = IMAGE.sub(" ", text)
    text = LINK.sub(r"\1", text)
    text = INLINE_MATH.sub(_inline_math_text, text)
    text = LINE_MARK.sub("", text)
    text = EMPHASIS.sub("", text)
    return WHITE_SPACE.sub(" ", text).strip()
