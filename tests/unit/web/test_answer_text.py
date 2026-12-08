import base64
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Page, sync_playwright

MODULE = Path(__file__).resolve().parents[3] / "organon" / "web" / "static" / "js" / "lib" / "answer-text.js"
CASES_SCRIPT = """
async (url) => {
  const { answerText } = await import(url);
  const options = ["Hace mucho tiempo", "No hace mucho tiempo", "En el futuro"];
  return [
    answerText({ back: "En un lugar de la Mancha" }, { front: "?" }),
    answerText({ accepted: ["Mancha"] }, { prompt: "?" }),
    answerText({ accepted: ["Mancha", "la Mancha"] }, { prompt: "?" }),
    answerText({ correct: [1] }, { prompt: "?", options }),
    answerText({ correct: [0, 2] }, { prompt: "?", options }),
    answerText({ value: 18, unit: "m" }, { prompt: "?" }),
  ];
}
"""


@pytest.fixture(scope="module")
def page() -> Iterator[Page]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser.new_page()
        browser.close()


def test_cases(page: Page) -> None:
    url = "data:text/javascript;base64," + base64.b64encode(MODULE.read_bytes()).decode()

    texts = page.evaluate(CASES_SCRIPT, url)

    assert texts == [
        "En un lugar de la Mancha",
        "Mancha",
        "- Mancha\n- la Mancha",
        "No hace mucho tiempo",
        "- Hace mucho tiempo\n- En el futuro",
        '```json\n{\n  "value": 18,\n  "unit": "m"\n}\n```',
    ]
