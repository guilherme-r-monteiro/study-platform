from playwright.sync_api import Page

MARK_SCRIPT = """
async ({ html, quotes }) => {
  const { markQuotes } = await import("/js/lib/mark-quotes.js");
  const container = document.createElement("div");
  container.innerHTML = html;
  const count = markQuotes(container, quotes);
  return {
    count,
    marks: [...container.querySelectorAll("mark")].map((mark) => mark.textContent),
    text: container.textContent,
  };
}
"""


def _mark(page: Page, base_url: str, html: str, quote: str) -> dict[str, object]:
    page.goto(base_url)
    return page.evaluate(MARK_SCRIPT, {"html": html, "quotes": [quote]})


def test_marks_first_match_case_folded(computer_page: Page, base_url: str) -> None:
    html = "<p>En un lugar de la Mancha</p><p>En un lugar de la Mancha</p>"

    result = _mark(computer_page, base_url, html, "en un LUGAR de la mancha")

    assert result["count"] == 1
    assert result["marks"] == ["En un lugar de la Mancha"]


def test_no_match_gives_no_mark(computer_page: Page, base_url: str) -> None:
    result = _mark(computer_page, base_url, "<p>En un lugar de la Mancha</p>", "no está en el texto")

    assert result["count"] == 0
    assert result["marks"] == []


def test_marks_across_elements_accents_and_white_space(computer_page: Page, base_url: str) -> None:
    html = "<p>El  <em>rocín</em>\nflaco corre</p>"

    result = _mark(computer_page, base_url, html, "el ROCIN flaco")

    assert result["marks"] == ["El  ", "rocín", "\nflaco"]
    assert result["text"] == "El  rocín\nflaco corre"
