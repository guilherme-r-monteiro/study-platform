# text: Markdown and plain text ingestor

The built-in ingestor for `.md`, `.markdown` and `.txt` files, on the contract `ingestor@1`.

| Rule | Detail |
|---|---|
| Headings | Each Markdown heading `#` to `######` starts a unit. Its level gives the parent. The structure origin is `heading` |
| Numbering patterns | A plain text line that fully matches one of the subject parameters `numbering_patterns` is a heading of level 1 |
| Paragraphs | Each paragraph is one passage. A paragraph of more than 400 tokens is cut at sentence ends |
| Locator | `{"line_start", "line_end"}`, 1-based and inclusive |
| No heading | One unit with the title of the source and the origin `page_range`. The pipeline then makes fixed ranges |
| Text before the first heading | One unit with the title of the source |
| Text of a heading that also has subheadings | A first child unit with the same title, so that each passage is in a leaf unit |
| Encoding | UTF-8. A byte order mark is removed |

Fixtures: `fixtures/files/two-headings.md`, its kit summary `fixtures/expected/two-headings.md.json` and its exact output lines `fixtures/expected/two-headings.md.jsonl`.

Check the plugin with `organon plugin check plugins/builtin/text`.
