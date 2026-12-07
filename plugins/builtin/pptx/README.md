# pptx: PowerPoint slide ingestor

The built-in ingestor for `.pptx` slide decks, on the contract `ingestor@1`.

| Rule | Detail |
|---|---|
| Units | One unit per slide title. The structure origin is `heading` |
| Levels | A title that matches `^\d+\.\d+`, or fully matches one of `numbering_patterns`, is level 2 under the last level-1 slide |
| No title | The slide joins the unit of the slide before it. A first slide without a title takes the title of the source |
| Passages | One per slide: bullets and notes as a Markdown list, tables as Markdown tables |
| Text of a chapter slide that has numbered slides | A first child unit with the same title |
| Locator | `{"page", "page_label": "slide <n>", "char_start", "char_end"}`; the span is in the text of the slide |
| Not read | Pictures, charts, and the footer, date and slide number fields |
| File that cannot be read | The worker returns the error `unreadable_file`, so the job fails with that code |

Fixtures: `fixtures/files/knots.pptx`, its kit summary `fixtures/expected/knots.pptx.json` and its exact output lines `fixtures/expected/knots.pptx.jsonl`.

Check the plugin with `organon plugin check plugins/builtin/pptx`.
