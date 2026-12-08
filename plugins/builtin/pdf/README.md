# pdf: PDF ingestor

The built-in ingestor for `.pdf` files, on the contract `ingestor@1`.

| Rule | Detail |
|---|---|
| Text layer | Markdown per page with `pymupdf4llm`. A two-column page uses the layout mode of `pymupdf_layout` |
| Outline | When the PDF has an outline, each entry is a unit. The structure origin is `toc` |
| Headings | Without an outline, a line is a heading when its font is at least 1.2 times the body size, or it is bold and matches a numbering pattern. The structure origin is `heading` |
| Numbering patterns | The subject parameter `numbering_patterns` and the defaults for `1.1` and `Capítulo 1` or `Chapter 1` |
| OCR | A page with less than 40 characters gets RapidOCR in a new child process for each page, two at a time, so the OCR memory has its own limit and does not grow with the page count. The page image is 200 dpi with a long side of at most 1700 pixels |
| Page labels | The PDF page label, else a number in the header or footer |
| Passages | 100 to 400 tokens inside one leaf unit. A passage can cross a page break. A passage of an OCR page stays on its page, so the report lists each OCR page |
| Locator | `{"page", "page_label", "char_start", "char_end", "page_end"?}`. The offsets are in the Markdown text of the page |
| Ready text layer | `params.text_layer_path` names a text file with `<!-- p.N impressa=X -->` marks. Its text replaces the extraction |

Fixtures: `fixtures/files/two-pages.pdf`, its kit summary `fixtures/expected/two-pages.pdf.json` and its exact output lines `fixtures/expected/two-pages.pdf.jsonl`.

Check the plugin with `organon plugin check plugins/builtin/pdf`.
