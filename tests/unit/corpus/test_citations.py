from organon.corpus.citations import check_quote

FIRST_PARAGRAPH = (
    "En un lugar de la Mancha, de cuyo nombre no quiero acordarme, no ha mucho tiempo que vivía un hidalgo de los "
    "de lanza en astillero, adarga antigua, rocín flaco y galgo corredor."
)


def test_exact_quote_matches_with_position() -> None:
    check = check_quote(FIRST_PARAGRAPH, "de cuyo nombre")
    assert (check.match, check.position, check.similarity) == (True, FIRST_PARAGRAPH.index("de cuyo nombre"), 1.0)
    assert check.best_match_text == "de cuyo nombre"


def test_case_diacritics_and_spaces_are_folded() -> None:
    check = check_quote(FIRST_PARAGRAPH, "VIVIA   un\nhidalgo")
    assert check.match
    assert check.best_match_text == "vivía un hidalgo"


def test_near_miss_gives_best_position_and_similarity() -> None:
    check = check_quote(FIRST_PARAGRAPH, "En un lugar de la Castilla")
    assert (check.match, check.position) == (False, 0)
    assert 0.7 <= check.similarity < 1
    assert check.best_match_text.startswith("En un lugar de la")


def test_short_quote_never_matches() -> None:
    check = check_quote(FIRST_PARAGRAPH, "En un")
    assert (check.match, check.position, check.similarity, check.best_match_text) == (False, None, 0, "")


def test_position_maps_back_to_original_offsets() -> None:
    passage = "Un cafe\u0301 en la  Mancha, sin prisa"
    check = check_quote(passage, "en la mancha")
    assert check.position == passage.index("en la")
    assert check.best_match_text == "en la  Mancha"


def test_match_that_ends_on_an_accent_keeps_the_combining_mark() -> None:
    assert check_quote("Tomamos un cafe\u0301 solo", "mos un cafe").best_match_text == "mos un cafe\u0301"


def test_passage_shorter_than_the_quote_is_one_window() -> None:
    check = check_quote("de la Mancha", "En un lugar de la Mancha")
    assert (check.match, check.position, check.best_match_text) == (False, 0, "de la Mancha")
