# epub: EPUB ingestor

The built-in ingestor for `.epub` books, on the contract `ingestor@1`.

| Rule | Detail |
|---|---|
| Units | The EPUB 3 navigation document, or the NCX, gives titles and levels. The structure origin is `toc` |
| Position of an entry | The anchor of its link; else the heading with the same text; else the start of the file |
| No navigation | One unit per spine item with its first heading as title. The structure origin is `heading` |
| Passages | Paragraphs as Markdown, 100 to 400 tokens. Tables and code blocks are never cut |
| Locator | `{"spine", "char_start", "char_end"}` in the Markdown text of the spine item |
| Not read | Images |
| File that cannot be read | The worker returns the error `unreadable_file`, so the job fails with that code |

Fixtures: `fixtures/files/weather.epub`, its kit summary `fixtures/expected/weather.epub.json` and its exact output lines `fixtures/expected/weather.epub.jsonl`.

Check the plugin with `organon plugin check plugins/builtin/epub`.
