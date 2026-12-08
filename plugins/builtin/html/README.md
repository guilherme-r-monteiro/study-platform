# html: web page ingestor

The built-in ingestor for `.html` and `.htm` files, on the contract `ingestor@1`.

| Rule | Detail |
|---|---|
| Content | trafilatura extracts the main content. A page without `main` or `article` gets its body in a `main` element first, so that the headings stay |
| Units | Headings `h1` to `h6` give units and levels. The structure origin is `heading` |
| No heading | One unit with the title of the source and the origin `page_range`. The pipeline then makes fixed ranges |
| Passages | Paragraphs, 100 to 400 tokens. Tables and code blocks are never cut |
| Locator | `{"heading_path", "char_start", "char_end"}` in the extracted Markdown |
| Network | None. The worker reads the downloaded raw file only |
| File that cannot be read | The worker returns the error `unreadable_file`, so the job fails with that code |

Fixtures: `fixtures/files/tides.html`, its kit summary `fixtures/expected/tides.html.json` and its exact output lines `fixtures/expected/tides.html.jsonl`.

Check the plugin with `organon plugin check plugins/builtin/html`.
