# Corpus pipeline

This document adopts the recommendation of the corpus study (2026-12-06): **structure-first hybrid retrieval**.
Each source becomes a tree of units from its own structure. Each leaf unit holds ordered passages with exact locators.
The agent writes unit cards with citations for the units that a path needs. The agent reads a full leaf unit to write items.
Search is BM25 and vectors with rank fusion, for cross-source checks and gaps.

Satisfies: `SYS_STUDY_SourceDownload`, `SYS_STUDY_RawCorpus`, `SYS_STUDY_OriginRecord`, `SYS_STUDY_TextExtraction`, `SYS_STUDY_UnitSplit`, `SYS_STUDY_CorpusOutline`, `SYS_STUDY_UnitRead`, `SYS_STUDY_CorpusSearch`, `SYS_STUDY_UnitCard`, `SYS_STUDY_RelatedUnits`, `SYS_STUDY_VerifyCitation`, `SYS_STUDY_SearchResultSize`, `SYS_STUDY_FormulaExtraction`, `SYS_STUDY_UnitFigures`, `SYS_STUDY_SourceFormats`, `SYS_STUDY_IngestReport`, `SYS_STUDY_StructureEdit`, `SYS_STUDY_ItemCitationCheck`.
Components: `CMP_SourceIntake`, `CMP_IngestPipeline`, `CMP_BuiltinIngestors`, `CMP_CorpusIndex`, `CMP_CorpusService`, `CMP_Transcriber`.
Decision: [0014](../decisions/0014-structure-first-hybrid-retrieval.md).

## 1. Pipeline

```mermaid
flowchart TB
    add[add_source: URL or local file] --> keep[Keep the file unchanged in the raw corpus; record the origin and the hash]
    keep --> pick[Pick the ingestor plugin for the file type]
    pick --> extract[Ingestor: text layer with locators, figures, formulas as LaTeX, tables]
    extract --> tree[Structure detection: unit tree]
    tree --> size[Size rules: split large leaves, merge small leaves]
    size --> manual[Apply stored manual edits; they win over detection]
    manual --> passages[Passages inside each leaf unit, with stable ids]
    passages --> index[Index: FTS5 BM25 and vectors on the prefix and the passage text]
    index --> report[Ingestion report]
    report --> agent[Agent: outline, unit read, cards, search, related units]
```

The ingest runs as a job. `add_source` returns the source id and the job id. `get_ingest_report` returns the report when the job ends.

## 2. Intake

| Step | Rule | Requirement |
|---|---|---|
| Download | Direct files over HTTPS (`httpx`). Audio and video pages through `yt-dlp`. A course is a list of sources with one parent record | `SYS_STUDY_SourceDownload` |
| Import | A local file is copied, never moved | `SYS_STUDY_SourceDownload` |
| Raw corpus | File stored once at `files/raw/<sha256>.<ext>`. Never changed | `SYS_STUDY_RawCorpus` |
| Origin | Title, type, URL or original path, date of entry, SHA-256 hash, language, license note | `SYS_STUDY_OriginRecord` |
| Same file twice | Same hash gives the existing source; the API says so | `SYS_STUDY_OriginRecord` |

The text layer and the index hold copyrighted text. They stay in the local subject folder.

## 3. Text extraction (ingestor plugins)

| Source type | Built-in ingestor | Text layer | Locator |
|---|---|---|---|
| PDF with a text layer | `pdf` (pymupdf and pymupdf4llm, the code of the existing installation, made generic) | Markdown per page; layout mode for two columns | PDF page (1-based), printed page label, character span in the page text |
| Scanned PDF or pages without text | `pdf` with OCR (RapidOCR) for each page with less than 40 characters | Same | Same, with an OCR flag on the passage |
| PDF with many formulas, tables or figures | `pdf-docling` (Docling with formula enrichment) | Markdown with LaTeX formulas and tables, figure images with captions | Same, plus a region box for figures |
| EPUB | `epub` | Markdown per spine item | Spine item and character offset |
| HTML page | `html` (readability extraction) | Markdown | Heading path and character offset |
| Markdown or plain text | `text` | As is | Line range |
| Audio | `media` (faster-whisper) | Transcript segments with times | Start and end time in seconds |
| Video | `media` (audio track through faster-whisper) | Same | Same |

The ingestor for a new format is a plugin on the ingestor contract ([plugin-architecture.md](plugin-architecture.md#45-ingestor), `SYS_STUDY_SourceFormats`).
Which PDF ingestor runs by default is chosen by the extraction test in slice 3: it counts the correct headings of both ingestors on fixture sources without an outline. The agent can force one in `add_source`.

**Formulas and tables** (`SYS_STUDY_FormulaExtraction`). The text layer keeps formulas as LaTeX in `$...$` and `$$...$$`, and tables as Markdown tables. A page where the ingestor cannot read a formula gets a warning in the ingestion report and keeps the page image locator, so the read section can show the page.

**Figures** (`SYS_STUDY_UnitFigures`). Each figure is an image file at `files/figures/<source>/<n>.png`, with its page, its region box and its caption. The figure links to the leaf unit that holds its page region.

## 4. Structure detection

```mermaid
flowchart TB
    start[Text layer] --> emb{Embedded structure? PDF outline, EPUB navigation, media chapters}
    emb -->|yes| use[Use it: origin toc or media_chapter]
    emb -->|no| head{Headings? Font size, bold, numbering patterns}
    head -->|yes| useh[Use them: origin heading]
    head -->|no| cut{Long enough for topic cuts?}
    cut -->|yes| topic[Cut where the similarity of neighbor windows falls: origin topic_cut]
    cut -->|no| range[Fixed page or time ranges: origin page_range, with a warning]
    use --> rules[Size rules]
    useh --> rules
    topic --> rules
    range --> rules
```

| Rule | Value |
|---|---|
| Leaf unit target size | 5 to 30 minutes: about 1,000 to 6,000 words, or 5 to 30 minutes of audio. Parameters per subject |
| Large leaf | Split at its subheadings, then at topic cuts |
| Small leaf | Merged with the next sibling under the same parent |
| Passage | One paragraph of 100 to 400 tokens, or 30 to 60 s of speech cut at segment ends. Never crosses a leaf unit. Can cross a page break; its locator then has two pages |
| Numbering patterns | A per-subject list of patterns (for example "Article 1", "Chapter II"), stored as a subject parameter, not in code |
| Topic cuts | The cosine of neighbor windows falls below the mean minus 0.5 standard deviations (the method of the existing installation) |

### 4.1 Stable ids

| Id | Rule |
|---|---|
| Source | Random id at entry, kept forever |
| Unit | Random id at first detection. A new detection keeps the id of a unit with the same title path and span |
| Passage | Hash of the normalized text and the locator. Same text in the same place gives the same id after a new extraction |

### 4.2 Structure edits

`edit_structure` takes `split`, `merge`, `rename` or `move`, each with a reason (`SYS_STUDY_StructureEdit`).
The platform stores each edit in `unit_edit`, and maps each old unit id to its new ids in `unit_id_map`.
A later detection runs the stored edits again after the size rules, so a manual edit wins.
Items, cards, path entries and schedules of an old unit follow the map.

### 4.3 Ingestion report

`get_ingest_report` returns (`SYS_STUDY_IngestReport`): the ingestor and its version, the structure origin, the unit count per level, the leaf sizes (minimum, median, maximum), the pages without text, the pages with OCR, the formulas that failed, and each warning with its locator.

## 5. Index and search

| Part | Choice |
|---|---|
| Indexed text | `source title › section path › passage text`. The prefix gives the context at no LLM cost |
| Lexical | SQLite FTS5 with BM25, `unicode61 remove_diacritics 2` |
| Vectors | A multilingual embedding model whose input limit is larger than the passage size, through fastembed (installed). The model name and version are stored with the vectors; a change rebuilds them. The retrieval test in slice 5 chooses the model |
| Fusion | Reciprocal rank fusion, k = 60, over the top 50 of each method |
| Reranker | Optional parameter of `search` (`bge-reranker-v2-m3`), off by default until the retrieval test shows a gain |
| Synonyms | Optional per-subject synonym and translation list, used to expand a query. It is subject data, not code |
| Result | Passages grouped to their leaf unit, in rank order, each with its text, its source, its locator and the score per method |
| Result size | Each result text is cut to the configured size, 1,000 tokens by default (`SYS_STUDY_SearchResultSize`) |

`related_units` (`SYS_STUDY_RelatedUnits`) takes a unit and returns the units of the other sources with the most similar passages: the mean of the top passage similarities, with the score and the origin `guess`.

### 5.1 Retrieval test

The first step of slice 5 is a test, before the model choice:

1. Build a fixture set from the existing installation: questions with a known source page.
2. Compare four variants: the current index; structure-aware passages with the prefix; the same with a larger multilingual model; the same with the reranker.
3. Measure the share of hits in the top 8, the build time and the memory.
4. Keep the smallest variant within 2 points of the best.

## 6. Agent reading and unit cards

| Operation | Use |
|---|---|
| `get_outline` | Path design: the unit tree with ids, titles, locators, sizes, minutes and the card summary where it exists (`SYS_STUDY_CorpusOutline`) |
| `get_unit` | Item writing: the full text of one leaf unit in reading order, each passage with its id and locator (`SYS_STUDY_UnitRead`) |
| `get_passage`, `get_context` | A passage and its neighbors, for a citation |
| `put_unit_card` | Summary, key terms, prerequisite units, citations (`SYS_STUDY_UnitCard`) |
| `verify_citation` | Passage id and quote: match yes or no and the position of the best match (`SYS_STUDY_VerifyCitation`) |

**Citation check.** A quote matches when its normalized text (white space folded, case folded, diacritics removed) occurs in the normalized passage text.
For a near miss, the response gives the best match position and its similarity, so the agent can correct the quote.
`put_unit_card` and `add_items` run the same check on each citation, and return a typed error per failed citation (`SYS_STUDY_ItemCitationCheck`).
Items cite passages, never unit cards.

**Without an agent.** `get_outline` returns titles, sizes and minutes. That is enough for the learner to read the corpus in the Corpus section.

## 7. What is reused from the existing installation

| Existing part | Use in the pipeline | Change |
|---|---|---|
| `scripts/ingest.py`: two-column detection, layout extraction, OCR fallback, printed page labels | `pdf` ingestor | Generic paths; output in the ingestor contract |
| `pscpp/livros.py`: headings from font size and bold | Structure detection | Numbering patterns become subject parameters |
| `scripts/search.py`, `pscpp/indice.py`: FTS5, vectors, rank fusion | Index and search | Units instead of page chunks; new model; prefix |
| `pscpp/trechos.py`, `pscpp/cards.py`: transcript windows and topic cuts | `media` ingestor and topic cuts | Windows become passages |
| `pscpp/cobertura.py`: recording to book links | `related_units` | Without the guess of chapters from exam questions |
| Glossary expansion in `scripts/search.py` | Synonym list | A file of the subject, not code |
