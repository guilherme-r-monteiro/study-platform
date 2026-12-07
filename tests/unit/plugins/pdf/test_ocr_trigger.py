from ocr import ocr_missing


def test_page_under_40_characters_gets_ocr() -> None:
    calls: list[list[int]] = []

    def stub(pages: list[int]) -> dict[int, str]:
        calls.append(pages)
        return {page: "recognized" for page in pages}

    found = ocr_missing({1: "x" * 40, 2: "   short   ", 3: "y" * 200}, stub)
    assert calls == [[2]]
    assert found == {2: "recognized"}


def test_no_ocr_call_when_each_page_has_text() -> None:
    assert ocr_missing({1: "x" * 40}, lambda pages: {0: "never"}) == {}
