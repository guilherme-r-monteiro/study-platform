from organon.corpus.tokens import count_tokens, cut_to_tokens

LONG_TOKENS = 30
LIMIT = 10


def test_cut_keeps_whole_tokens_and_flags_truncation() -> None:
    text = " ".join(f"palabra{n}," for n in range(LONG_TOKENS // 2))
    assert count_tokens(text) == LONG_TOKENS
    cut, truncated = cut_to_tokens(text, LIMIT)
    assert truncated is True
    assert count_tokens(cut) == LIMIT
    assert text.startswith(cut)
    assert cut.endswith(",")
    short = "En un lugar"
    assert cut_to_tokens(short, LIMIT) == (short, False)
