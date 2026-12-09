# Extraction test: PDF ingestors

The command `organon corpus extraction-test --write-doc` writes this file.

Fixtures: `es-quijote-headings.pdf`, `formulas.pdf`.

| Ingestor | Version | Correct headings | Expected headings | Formulas found | Expected formulas | Seconds |
|---|---|---|---|---|---|---|
| pdf | 1.0.0 | 19 | 19 | 0 | 3 | 1.01 |
| pdf-docling | 1.0.0 | 16 | 19 | 3 | 3 | 127.67 |

The chosen ingestor has the most correct headings, then the most formulas. A tie keeps `pdf`.

Chosen ingestor: `pdf`.
