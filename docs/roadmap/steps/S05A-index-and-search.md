# S05A: Retrieval test, index, search and related units

Wave 5. Model class: strong model (the model choice comes from a measured test). Size: L. Slice: 5.

## 1. Goal

Index every passage with BM25 (SQLite FTS5) and vectors, with a prefix of the source title and the section path. Give the agent a hybrid search with reciprocal rank fusion, results cut to a size limit, and the related units of other sources.
First run a retrieval test that chooses the embedding model, and commit its report.

- System requirements delivered: `SYS_STUDY_CorpusSearch`, `SYS_STUDY_SearchResultSize`, `SYS_STUDY_RelatedUnits`.
- Acceptance scenarios moved forward: `VAL_STUDY_SetUpPathWithAgent` (cross-source checks), `VAL_STUDY_ItemTracesToSource` (the agent finds the passage to cite).

## 2. Depends on

| Step | What it gives |
|---|---|
| S03B | Units, passages, `get_unit`, the after-ingest hook `register_after_ingest`, `reingest_source`, `update_corpus_params` |
| S01A | Job runner, migrations, `param` table, `organon setup` |

## 3. Architecture slice

Components: `CMP_CorpusIndex`.
Read first: [corpus-pipeline.md §5](../../architecture/corpus-pipeline.md), [decision 0014](../../decisions/0014-structure-first-hybrid-retrieval.md), and the existing code to reuse: `pscpp/indice.py`, `scripts/search.py` (FTS5, vectors, rank fusion, glossary expansion), `testes/apoio.py::embed_falso` (a fake embedder for tests).

### 3.1 Retrieval test (first task of the step)

`tools/retrieval_test.py`, run as `python tools/retrieval_test.py --queries <file.json> --corpus <files...> --out <report.json>`.

1. **Public set.** `tests/fixtures/retrieval/es-queries.json`, written in this step from `es-quijote.md`: 12 queries, each `{"query", "expect_contains"}` where `expect_contains` is a string of the one passage that answers it. It holds the three quotes Q1, Q2 and Q3 of [protocol §7.2](../verification-protocol.md#72-known-text-for-citations), three of them without diacritics (for example `vivia un hidalgo`), and six paraphrases in Spanish or English (for example `the narrator does not want to remember the name of the village`).
2. **Existing set.** With `--legacy <path of desempenho.sqlite and indice/base.sqlite>`, the test also builds the questions with a known source page from the existing installation. This set is local data, out of git; it runs only on the computer of the learner. Its numbers go to the committed report.
3. **Variants.** (a) lexical only, as the current index; (b) structure-aware passages with the prefix, hybrid with `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (current model, input limit 128 tokens); (c) the same with `intfloat/multilingual-e5-large` (input limit 512 tokens); (d) the same with `jinaai/jina-embeddings-v3` (input limit 8192 tokens); (e) the best of (b) to (d) with the reranker `BAAI/bge-reranker-v2-m3`. A variant whose model fastembed 0.9.1 does not list in `TextEmbedding.list_supported_models()` is reported as `unsupported` and skipped.
4. **Measures.** Share of queries with the expected passage in the top 8, index build time, peak memory (resident set size).
5. **Choice.** The smallest model (by file size) within 2 points of the best share, with an input limit larger than 400 tokens. Write `{"variants": [{"id", "model", "hits_top8", "queries", "share", "build_s", "peak_mb", "status"}], "chosen": {"model", "reranker_default": false or true}}`.
6. Commit the report as `docs/analises/retrieval-test-2026-12.md` (a table of the variants, the choice and the date) and its JSON next to it.

The chosen model is the constant `EMBEDDING_MODEL` in `organon/corpus/embedding.py`, with its version `EMBEDDING_MODEL_VERSION` (the model revision). `organon setup` downloads it (add it to `organon/setup_models.py` with file hashes).

### 3.2 Modules and their public interfaces

| Module | Public interface |
|---|---|
| `organon/corpus/embedding.py` | `EMBEDDING_MODEL`, `EMBEDDING_MODEL_VERSION`; `embed(texts: list[str], kind: Literal["query", "passage"]) -> list[np.ndarray]` (normalized float32; adds the query and passage prefixes that a model needs, for example `query: ` and `passage: ` for e5). Tests replace it with a fake embedder |
| `organon/corpus/index.py` | `index_source(conn, source_id) -> int` (registered with `register_after_ingest`; runs as job kind `index`); `rebuild_vectors(conn) -> int` when the stored model differs from `EMBEDDING_MODEL`; `index_text(source_title, unit_path, passage_text) -> str` = `"<source title> › <path joined with ' › '> › <passage text>"` |
| `organon/corpus/search.py` | Pure fusion: `rrf(rankings: list[list[str]], k=60) -> list[tuple[str, float]]`; services `search(...)`, `related_units(...)` |
| `organon/corpus/tokens.py` | `count_tokens(text) -> int` = number of matches of `\w+|[^\w\s]`; `cut_to_tokens(text, max_tokens) -> (str, bool)` cuts at the last whole token |
| `organon/corpus/synonyms.py` | `expand(query, pairs) -> list[str]` from the subject file `files/synonyms.csv` (two columns, no header); no file means no expansion |
| `organon/ops/search.py` | The operations below |

### 3.3 Operations

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `search` | A | no | `{"subject_id", "query": str (1 to 1000), "scope"?: {"source_ids"?: [], "unit_ids"?: []}, "mode"?: "lexical" or "semantic" or "hybrid" (default hybrid), "k"?: 1 to 50 (default 8), "rerank"?: bool (default false), "max_tokens"?: 50 to 4000 (default the subject parameter `search.max_tokens`, 1000)}` | `{"results": [{"unit_id", "unit_title", "unit_path": [titles], "source": {"source_id", "title"}, "score", "scores": {"lexical": float or null, "semantic": float or null, "fused": float}, "passages": [{"passage_id", "text", "locator"}], "text", "truncated": bool}], "model": {"name", "version"}, "warnings": ["lexical_only"] or []}`. Results are leaf units in rank order. `passages` are the matching passages of that unit in rank order. `text` is those passages joined with a blank line and cut to `max_tokens` tokens; `passages[].text` are cut so that their sum is at most `max_tokens` |
| `related_units` | A | no | `{"subject_id", "unit_id", "k"?: 1 to 20 (default 5)}` | `{"units": [{"unit_id", "title", "unit_path", "source_id", "score", "origin": "guess"}]}`: leaf units of other sources only; score = mean of the top 3 cosine similarities between the passages of the two units; descending |
| `rebuild_index` | A | yes | `{"subject_id"}` | `{"job_id"}` |

Errors: `unknown_unit` 404; `reranker_not_installed` 422 when `rerank` is true and the reranker model is not downloaded (its download is in `organon setup --reranker`).

Search rules:

1. Lexical: FTS5 `MATCH` on the query terms (each term quoted, joined with `OR`), BM25 order, top 50; diacritics removed by the tokenizer.
2. Semantic: cosine of the query vector against all passage vectors of the scope, top 50 (a NumPy matrix product; enough for the size of one subject).
3. Hybrid: `rrf` over both lists with k = 60, then group by leaf unit; the unit score is its best passage score. When the embedding model is not installed, hybrid mode gives the lexical results and the warning `lexical_only`; semantic mode fails with `model_not_installed`.
4. Synonyms: each expansion runs the lexical search too; its list joins the fusion.
5. Retired units are never in results.

### 3.4 Tables (migration `0500_search_index.sql`)

| Table | Definition |
|---|---|
| `passage_fts` | `CREATE VIRTUAL TABLE passage_fts USING fts5(prefix, text, passage_id UNINDEXED, tokenize = 'unicode61 remove_diacritics 2')` |
| `passage_vector` | `passage_id TEXT PRIMARY KEY REFERENCES passage(id)`, `model TEXT NOT NULL`, `model_version TEXT NOT NULL`, `vector BLOB NOT NULL` (float32, little endian) |

The index of a source is replaced as a whole in one transaction after each ingest of that source.

### 3.5 Must not change

`pscpp/indice.py`, `scripts/search.py`, `indice/` (the existing index stays in use by the existing installation), the modules of S03B except the hook registration, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

fastembed 0.9.1, numpy 2.5.5. No new library for FTS5 (SQLite of Python 3.12).

## 5. Files to create or change

```text
tools/retrieval_test.py
tests/fixtures/retrieval/es-queries.json
docs/analises/retrieval-test-2026-12.md  docs/analises/retrieval-test-2026-12.json
organon/corpus/embedding.py  index.py  search.py  tokens.py  synonyms.py
organon/ops/search.py
organon/setup_models.py                         the chosen model (and the reranker under --reranker)
organon/store/migrations/0500_search_index.sql
pyproject.toml
tests/unit/corpus/test_rrf.py  test_tokens.py  test_index_text.py  test_synonyms.py  test_related_units.py
tests/integration/test_search_api.py  test_reindex_on_model_change.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_rrf.py::test_fusion_order_known_example` | Two fixed lists give the known fused order and scores with k = 60 |
| `test_tokens.py::test_cut_keeps_whole_tokens_and_flags_truncation` | A 30-token text cut to 10 gives 10 tokens and `truncated` true; a short text is unchanged |
| `test_index_text.py::test_prefix_has_source_and_section_path` | The index text starts with `Don Quijote › Capítulo 1 › 1.1 › ` |
| `test_synonyms.py::test_expansion_from_subject_file` | The pair `hidalgo,nobleman` expands an English query |
| `test_related_units.py::test_only_other_sources_and_descending` | With a fake embedder, units of the same source are absent and scores go down |
| `test_search_api.py::test_lexical_ignores_diacritics` | `vivia` finds the passage with `vivía` |
| `test_search_api.py::test_results_are_leaf_units_with_locators` | Each result has a leaf `unit_id`, a source, passages with locators |
| `test_search_api.py::test_max_tokens_cuts_each_result` | With `max_tokens` 50, `count_tokens(text) <= 50` for each result |
| `test_reindex_on_model_change.py::test_changed_model_rebuilds_vectors` | A stored vector of another model name is rebuilt by `rebuild_index` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S05A`, then:

```bash
run_val.sh VAL_DEV_S05A_0.1 -- "organon setup"
run_val.sh VAL_DEV_S05A_0.2 -- "serve.sh start"
api() { curl -sf -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
export -f api
awk '/^# Capítulo 1/{p=1} /^# Capítulo 2/{p=0} p' tests/fixtures/corpus/es-quijote.md > "$WORK/copia-cap1.md"
cat > "$WORK/corpus2.json" <<JSON
{"steps": [
  {"op": "create_subject", "body": {"title": "Spanish", "language": "es"}, "save": {"subject": ".subject_id"}},
  {"op": "update_corpus_params", "body": {"subject_id": "\${subject}", "leaf_min_words": 50}},
  {"op": "add_source", "body": {"subject_id": "\${subject}", "file_path": "$PWD/tests/fixtures/corpus/es-quijote.md", "type": "text", "language": "es", "title": "Don Quijote"}, "save": {"source": ".source_id", "job": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "\${job}"}, "until": ".state == \"done\"", "timeout_s": 600},
  {"op": "add_source", "body": {"subject_id": "\${subject}", "file_path": "$WORK/copia-cap1.md", "type": "text", "language": "es", "title": "Copia del capítulo 1"}, "save": {"source2": ".source_id", "job2": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "\${job2}"}, "until": ".state == \"done\"", "timeout_s": 600},
  {"op": "_test/run_jobs", "body": {}},
  {"op": "get_outline", "body": {"subject_id": "\${subject}", "source_id": "\${source}"}, "save": {"leaf1": "[.. | objects | select(.is_leaf == true)][0].unit_id", "leaf1_title": "[.. | objects | select(.is_leaf == true)][0].title"}}
]}
JSON
run_val.sh VAL_DEV_S05A_0.3 -- "apiseq.py $WORK/corpus2.json --vars $EVIDENCE/vars.json"
export SUBJECT=$(jq -r .subject $EVIDENCE/vars.json)
```

`VAL_DEV_S05A_0` is the setup. `_test/run_jobs` makes sure that the index jobs of both sources have ended.

```gherkin
Scenario: VAL_DEV_S05A_1 Known queries return the expected passage in the top 8
  # covers: SYS_STUDY_CorpusSearch
  Given the fixture corpus is ingested and indexed
  When the verifier runs each of the 12 queries of the public set in hybrid mode
  Then for each query, a passage of the top 8 results contains the expected text
  And each result is a leaf unit with its text, its source and passage locators
```

```bash
run_val.sh VAL_DEV_S05A_1.1 -- "jq -c '.[]' tests/fixtures/retrieval/es-queries.json | while read -r q; do Q=\$(jq -r .query <<<\"\$q\"); X=\$(jq -r .expect_contains <<<\"\$q\"); api search \"\$(jq -n --arg s $SUBJECT --arg q \"\$Q\" '{subject_id: \$s, query: \$q, k: 8}')\" | jq -e --arg x \"\$X\" '[.results[:8][].passages[].text] | any(contains(\$x))' > /dev/null || { echo \"miss: \$Q\"; exit 1; }; done"
run_val.sh VAL_DEV_S05A_1.2 -- "test \$(jq length tests/fixtures/retrieval/es-queries.json) -eq 12"
run_val.sh VAL_DEV_S05A_1.3 -- "api search '{\"subject_id\": \"$SUBJECT\", \"query\": \"En un lugar de la Mancha\"}' | jq -e '(.results | length) >= 1 and (.results | all((.unit_id | length) > 0 and (.text | length) > 0 and .source.source_id != null and (.passages | all(.locator.line_start >= 1))))'"
```

Pass condition: each command exits 0. The step fails if the public set is changed to fewer than 12 queries (command 2).

```gherkin
Scenario: VAL_DEV_S05A_2 Lexical search ignores diacritics and each mode answers
  # covers: SYS_STUDY_CorpusSearch
  Given the indexed corpus
  When the verifier searches "vivia un hidalgo" in lexical, semantic and hybrid mode
  Then each mode returns the passage with "vivía un hidalgo" in its top 8, with the score of its mode
```

```bash
run_val.sh VAL_DEV_S05A_2 -- "for m in lexical semantic hybrid; do api search \"{\\\"subject_id\\\": \\\"$SUBJECT\\\", \\\"query\\\": \\\"vivia un hidalgo\\\", \\\"mode\\\": \\\"\$m\\\"}\" | jq -e --arg m \$m '([.results[:8][].passages[].text] | any(contains(\"vivía un hidalgo\"))) and (if \$m == \"lexical\" then .results[0].scores.lexical != null elif \$m == \"semantic\" then .results[0].scores.semantic != null else .results[0].scores.fused != null end)' || exit 1; done"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S05A_3 Each result text is cut to the size limit
  # covers: SYS_STUDY_SearchResultSize
  Given the indexed corpus
  When the verifier searches with max_tokens 50, and with no max_tokens
  Then each result text has at most 50 tokens and is marked truncated when it was cut
  And with the default each result text has at most 1000 tokens
```

```bash
TOK='def ntok: [scan("\\w+|[^\\w\\s]")] | length;'
run_val.sh VAL_DEV_S05A_3.1 -- "api search '{\"subject_id\": \"$SUBJECT\", \"query\": \"hidalgo\", \"max_tokens\": 50}' | jq -e '$TOK (.results | length) > 0 and (.results | all((.text | ntok) <= 50)) and (.results | any(.truncated == true))'"
run_val.sh VAL_DEV_S05A_3.2 -- "api search '{\"subject_id\": \"$SUBJECT\", \"query\": \"hidalgo\", \"k\": 20}' | jq -e '$TOK .results | all((.text | ntok) <= 1000)'"
```

Pass condition: each command exits 0. The jq function `ntok` counts tokens with the same rule as `organon/corpus/tokens.py`.

```gherkin
Scenario: VAL_DEV_S05A_4 Related units come from other sources with a score
  # covers: SYS_STUDY_RelatedUnits
  Given two sources, the second one a copy of chapter 1
  When the verifier asks for the units related to the first leaf of the first source
  Then each returned unit is from the second source, the scores go down, the origin is guess
  And the first returned unit has the same title as the first leaf
```

```bash
L1=$(jq -r .leaf1 $EVIDENCE/vars.json); T1=$(jq -r .leaf1_title $EVIDENCE/vars.json); S2=$(jq -r .source2 $EVIDENCE/vars.json)
run_val.sh VAL_DEV_S05A_4 -- "api related_units '{\"subject_id\": \"$SUBJECT\", \"unit_id\": \"$L1\", \"k\": 5}' | jq -e --arg s2 $S2 --arg t \"$T1\" '(.units | length) >= 1 and (.units | all(.source_id == \$s2 and .origin == \"guess\")) and ([.units[].score] == ([.units[].score] | sort | reverse)) and .units[0].title == \$t'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S05A_5 The retrieval test report exists and matches the code
  # covers: SYS_STUDY_CorpusSearch
  Given the committed retrieval test report
  When the verifier runs the test again on the public set
  Then the report names the chosen model, the code uses the same model, and the chosen variant has at least 11 of 12 hits in the top 8
```

```bash
run_val.sh VAL_DEV_S05A_5.1 -- "python tools/retrieval_test.py --queries tests/fixtures/retrieval/es-queries.json --corpus tests/fixtures/corpus/es-quijote.md --out $EVIDENCE/retrieval.json"
run_val.sh VAL_DEV_S05A_5.2 -- "M=\$(jq -r .chosen.model docs/analises/retrieval-test-2026-12.json); grep -q \"EMBEDDING_MODEL = \\\"\$M\\\"\" organon/corpus/embedding.py && jq -e --arg m \"\$M\" '[.variants[] | select(.model == \$m and .status != \"unsupported\")][0].hits_top8 >= 11' $EVIDENCE/retrieval.json"
run_val.sh VAL_DEV_S05A_5.3 -- "grep -q 'chosen' docs/analises/retrieval-test-2026-12.md"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S05A_6 The tests pass
  # covers: SYS_STUDY_CorpusSearch, SYS_STUDY_SearchResultSize, SYS_STUDY_RelatedUnits
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S05A_6 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- The citation check and unit cards (S05B).
- A reranker on by default: only when the retrieval test shows a gain (then `chosen.reranker_default` is true and the default of `rerank` follows it).
- Indexing of recordings of the existing installation (S17B, group "recordings").
