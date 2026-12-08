import re

TOKEN = re.compile(r"\w+|[^\w\s]")


def count_tokens(text: str) -> int:
    return len(TOKEN.findall(text))


def cut_to_tokens(text: str, max_tokens: int) -> tuple[str, bool]:
    matches = list(TOKEN.finditer(text))
    if len(matches) <= max_tokens:
        return text, False
    if max_tokens <= 0:
        return "", True
    return text[: matches[max_tokens - 1].end()], True
