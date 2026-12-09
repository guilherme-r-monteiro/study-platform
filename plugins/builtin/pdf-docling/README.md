# pdf-docling: PDF ingestor with formulas and figures

The built-in ingestor for `.pdf` files with formulas, tables or figures, on the contract `ingestor@1`.

## Install

Docling and PyTorch are large, so they are the optional extra `docling`.

```bash
pip install -e ".[docling]"
organon setup
```

`organon setup` downloads the Docling models into `<ORGANON_HOME>/models/docling`. The ingestor downloads nothing at run time.
Without the extra, the ingestor gives the error `extra_not_installed`.

## Rules

| Rule | Detail |
|---|---|
| Formulas | LaTeX, as `$$...$$` blocks and `$...$` inline |
| Failed formula | A formula without LaTeX gives the warning `formula_failed` with its page |
| Tables | Markdown tables |
| Figures | One PNG file per picture, with its page, its region in PDF points from the top left corner and its caption |
| Outline | When the PDF has an outline, each entry is a unit. The structure origin is `toc` |
| Headings | Without an outline, the section headers of Docling give the units. The structure origin is `heading` |
| Page labels | The rules of the `pdf` ingestor (`../pdf/worker/labels.py`) |
| Scanned pages | No OCR. A page without text gives the warning `page_without_text`. Use the `pdf` ingestor for scanned sources |
