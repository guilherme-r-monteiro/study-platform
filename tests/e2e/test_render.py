from urllib.parse import urlparse

import pytest
from playwright.sync_api import Page, expect

CHECK_PAGE = "/dev/render-check.html"
CHECK_MAIN = "[data-testid=render-check]"
RENDER_SCRIPT = """
async ({ markdown, fenceLanguages }) => {
  const { renderMarkdown } = await import('/js/render.js');
  const container = document.querySelector('[data-testid=render-check]');
  const fenceRenderers = Object.fromEntries(fenceLanguages.map((language) => [language, () => {}]));
  renderMarkdown(container, markdown, { fenceRenderers });
}
"""
PAGE_FITS_SCRIPT = "document.documentElement.scrollWidth <= window.innerWidth"
ALL_WRAPPED_SCRIPT = """
[...document.querySelectorAll('[data-testid=render-check] :is(table, pre, .katex-display)')]
  .every((element) => element.parentElement.matches('.wide-block'))
"""


def _open_check_page(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}{CHECK_PAGE}")
    expect(page.locator(f"{CHECK_MAIN} table")).to_be_visible()


def _render(page: Page, base_url: str, markdown: str, fence_languages: list[str] | None = None) -> None:
    _open_check_page(page, base_url)
    page.evaluate(RENDER_SCRIPT, {"markdown": markdown, "fenceLanguages": fence_languages or []})


def test_raw_html_is_text(computer_page: Page, base_url: str) -> None:
    _open_check_page(computer_page, base_url)

    assert computer_page.evaluate("typeof window.__pwned") == "undefined"
    expect(computer_page.locator(CHECK_MAIN)).to_contain_text("<script>window.__pwned = 1</script>")
    expect(computer_page.locator(f"{CHECK_MAIN} img")).to_have_count(0)


def test_math_renders_inline_and_display(computer_page: Page, base_url: str) -> None:
    _open_check_page(computer_page, base_url)

    expect(computer_page.locator(".katex")).to_have_count(3)
    expect(computer_page.locator(".katex-display")).to_have_count(1)
    expect(computer_page.locator(".katex-error")).to_have_count(0)


def test_math_source_survives_markdown(computer_page: Page, base_url: str) -> None:
    markdown = "$$\n\\begin{matrix} a \\\\ b \\end{matrix}\n= c\n$$\n\nSet $\\{ *x*, y \\}$ here."

    _render(computer_page, base_url, markdown)

    sources = computer_page.locator(f"{CHECK_MAIN} annotation").all_text_contents()
    assert [source.strip() for source in sources] == [
        "\\begin{matrix} a \\\\ b \\end{matrix}\n= c",
        "\\{ *x*, y \\}",
    ]
    expect(computer_page.locator(".katex-error")).to_have_count(0)


def test_broken_formula_shows_its_source(computer_page: Page, base_url: str) -> None:
    _render(computer_page, base_url, "$\\frac{a}$")

    expect(computer_page.locator(".katex-error")).to_have_text("\\frac{a}")


def test_known_language_is_highlighted(computer_page: Page, base_url: str) -> None:
    _open_check_page(computer_page, base_url)

    assert computer_page.locator("pre code.language-python [class^=hljs-]").count() > 0


def test_unknown_fence_shows_as_code(computer_page: Page, base_url: str) -> None:
    _open_check_page(computer_page, base_url)

    expect(computer_page.locator("pre code.language-abc")).to_have_count(1)
    expect(computer_page.locator("pre code.language-abc")).to_have_text("X:1\nK:C\nCDEF|\n")


def test_fence_renderer_option_makes_placeholder(computer_page: Page, base_url: str) -> None:
    _render(computer_page, base_url, "```abc\n<b>$x$</b>\n```", ["abc"])

    expect(computer_page.locator("[data-fence-lang=abc]")).to_have_text("<b>$x$</b>\n")
    expect(computer_page.locator(".wide-block > [data-fence-lang=abc]")).to_have_count(1)
    expect(computer_page.locator(".katex")).to_have_count(0)


def test_escaped_dollar_is_not_math(computer_page: Page, base_url: str) -> None:
    _render(computer_page, base_url, "Pay \\$5 and \\$10 now.")

    expect(computer_page.locator(CHECK_MAIN)).to_contain_text("Pay $5 and $10 now.")
    expect(computer_page.locator(".katex")).to_have_count(0)


@pytest.mark.parametrize(
    ("markdown", "text"),
    [
        ("Pay $5 and $10 now.", "Pay $5 and $10 now."),
        ("Prices $5 and **$10** today", "Prices $5 and $10 today"),
        ("De R$5 a R$10 hoje", "De R$5 a R$10 hoje"),
        ("Cost $5, see [link](https://example.org/?a=$b) now", "Cost $5, see link now"),
    ],
)
def test_dollar_amounts_are_text(computer_page: Page, base_url: str, markdown: str, text: str) -> None:
    _render(computer_page, base_url, markdown)

    expect(computer_page.locator(CHECK_MAIN)).to_have_text(text)
    expect(computer_page.locator(".katex")).to_have_count(0)


@pytest.mark.parametrize(
    ("markdown", "links", "target"),
    [
        ("[a](https://example.org/)", 1, "_blank"),
        ("[a](#/today)", 1, None),
        ("[a](mailto:a@example.org)", 1, None),
        ("[a](javascript:alert(1))", 0, None),
        ("[a](ftp://example.org/)", 0, None),
        ("![a](https://example.org/a.png)", 1, "_blank"),
    ],
)
def test_link_schemes(computer_page: Page, base_url: str, markdown: str, links: int, target: str | None) -> None:
    _render(computer_page, base_url, markdown)

    anchors = computer_page.locator(f"{CHECK_MAIN} a")
    expect(anchors).to_have_count(links)
    expect(computer_page.locator(f"{CHECK_MAIN} img")).to_have_count(0)
    if links:
        assert anchors.get_attribute("target") == target
        assert anchors.get_attribute("rel") == ("noopener noreferrer" if target else None)


def test_wide_blocks_wrapped_and_scroll(phone_page: Page, base_url: str) -> None:
    _open_check_page(phone_page, base_url)

    assert phone_page.evaluate(ALL_WRAPPED_SCRIPT)
    table_block = phone_page.locator(".wide-block[aria-label=Table]")
    assert table_block.evaluate("(block) => block.scrollWidth > block.clientWidth")
    assert phone_page.evaluate(PAGE_FITS_SCRIPT)


def test_long_text_does_not_widen_the_page(phone_page: Page, base_url: str) -> None:
    markdown = f"{'w' * 300} `{'c' * 300}` https://example.org/{'p' * 300}\n\nInline $\\text{{{'m' * 300}}}$ math."

    _render(phone_page, base_url, markdown)

    assert phone_page.evaluate(PAGE_FITS_SCRIPT)


@pytest.mark.parametrize("wrapper", ["**{}**", "*{}*", "[{}](#/today)", "- **{}**"])
def test_wide_nested_formula_does_not_widen_the_page(phone_page: Page, base_url: str, wrapper: str) -> None:
    _render(phone_page, base_url, wrapper.format(f"$\\text{{{'m' * 300}}}$"))

    expect(phone_page.locator(f"{CHECK_MAIN} .katex")).to_have_count(1)
    assert phone_page.evaluate(PAGE_FITS_SCRIPT)


def test_no_request_to_other_hosts(computer_page: Page, base_url: str) -> None:
    requested: list[str] = []
    computer_page.on("request", lambda request: requested.append(request.url))

    _open_check_page(computer_page, base_url)
    computer_page.wait_for_load_state("networkidle")

    assert requested
    assert {urlparse(url).netloc for url in requested if not url.startswith("data:")} == {urlparse(base_url).netloc}
