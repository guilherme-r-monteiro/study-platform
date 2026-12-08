# S05B: Citation check and unit cards

Wave 5. Model class: low-budget implementer (text normalization and one table). Size: S. Slice: 5.

## 1. Goal

Give the agent an exact check of a quote against a passage, with the best position of a near miss, and let the agent store a unit card (summary, key terms, prerequisites, idea units) whose every citation passes that check.
The same check function is used later by `add_items` (S06B).

- System requirements delivered: `SYS_STUDY_VerifyCitation`, `SYS_STUDY_UnitCard`.
- Acceptance scenarios moved forward: `VAL_STUDY_ItemTracesToSource`, `VAL_STUDY_SetUpPathWithAgent` (cards for path design).

## 2. Depends on

| Step | What it gives |
|---|---|
| S03B | Passages, units, `get_outline` (with the `card_summary` field), `get_unit`, error codes `unknown_unit` and `unknown_passage` |
| S01A | Operation registry, migrations |

## 3. Architecture slice

Components: `CMP_CorpusService`.
Read first: [corpus-pipeline.md §6](../../architecture/corpus-pipeline.md), [data-model.md §2.1](../../architecture/data-model.md) (`unit_card`, `citation`), [learning-engine.md §3](../../architecture/learning-engine.md) (idea units).

### 3.1 Modules and their public interfaces

| Module | Public interface |
|---|---|
| `organon/corpus/citations.py` | Pure: `normalize(text) -> (str, list[int])` returns the normalized text (NFKD, combining marks removed, case folded, each run of white space folded to one space, stripped) and, for each normalized character, its offset in the original text. `check_quote(passage_text, quote) -> CitationCheck(match: bool, position: int or None, similarity: float, best_match_text: str)`. Match when the normalized quote occurs in the normalized passage; `position` is the original offset of the first occurrence. Else, the best window of the same length as the normalized quote, by `difflib.SequenceMatcher.ratio`, scanned at each character start; `position` and `best_match_text` come from that window; `similarity` is the ratio rounded to 3 decimals. A quote shorter than 8 normalized characters gives `match` false with `similarity` 0 |
| `organon/corpus/citations.py` | `verify_citations(conn, citations: list[CitationIn], field_prefix: str) -> list[ErrorEntry]`: one `citation_mismatch` entry per failed citation, with `field` = `<prefix>[i].quote` and a message `best position <n>, similarity <s>: "<best match text>"`; an unknown passage gives `unknown_passage` with `field` = `<prefix>[i].passage_id`. S06B imports it |
| `organon/corpus/cards.py` | `put_unit_card(...)`, `get_unit_card(...)` services |
| `organon/corpus/outline.py` (S03B) | One change: with `with_cards` true, `card_summary` is the summary of the latest card of the unit |
| `organon/ops/cards.py` | The operations below |

### 3.2 Operations

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `verify_citation` | A | no | `{"subject_id", "passage_id", "quote": str (1 to 2000)}` | `{"match": bool, "position": int or null, "similarity": float, "best_match_text": str}`. Unknown passage: 404 `unknown_passage` |
| `put_unit_card` | A | yes | `{"subject_id", "unit_id", "summary": str (1 to 4000), "key_terms": [{"term", "definition"?}], "prerequisites": [unit ids], "citations": [{"passage_id", "quote"}] (1 or more), "idea_units"?: [{"text": str, "citations": [{"passage_id", "quote"}]}]}` | `{"card_id", "citations": [{"citation_id", "passage_id", "match_position"}], "idea_units": [{"idea_unit_id", "text"}]}`. Any failed citation: 422 with one entry per failed citation (fields `citations[i].quote` or `idea_units[j].citations[i].quote`), and nothing is stored |
| `get_unit_card` | A, W | no | `{"subject_id", "unit_id"}` | The latest card: `{"card_id", "unit_id", "summary", "key_terms", "prerequisites", "citations": [{"citation_id", "passage_id", "quote", "match_position"}], "idea_units": [{"idea_unit_id", "text", "citations": [...]}], "author", "written_at"}`; no card: 404 `unknown_card` |

Rules:

1. A card cites passages of its own unit or of its prerequisite units only; another passage gives `citation_outside_unit` (422).
2. A prerequisite must be a unit of the same subject; else `unknown_unit` with `field` `prerequisites[i]`.
3. A new card for a unit adds a row; `get_unit_card` and the outline use the latest. Older cards stay.
4. `author` is `agent` for the API.

### 3.3 Tables (migration `0510_unit_cards.sql`)

| Table | Definition |
|---|---|
| `unit_card` | `id TEXT PRIMARY KEY` (`c-` plus 10 hex), `unit_id TEXT NOT NULL REFERENCES unit(id)`, `summary TEXT NOT NULL`, `key_terms_json TEXT NOT NULL`, `prerequisites_json TEXT NOT NULL`, `idea_units_json TEXT NOT NULL` (list of `{"idea_unit_id", "text"}`), `author TEXT NOT NULL`, `written_at TEXT NOT NULL` |
| `citation` | `id TEXT PRIMARY KEY`, `owner_kind TEXT NOT NULL CHECK (owner_kind IN ('card','idea_unit','item'))`, `owner_id TEXT NOT NULL`, `passage_id TEXT NOT NULL REFERENCES passage(id)`, `quote TEXT NOT NULL`, `match_position INTEGER NOT NULL` |

### 3.4 Must not change

The pipeline modules of S03B (only `outline.py` changes, as in §3.1, and `pipeline.py`, as below), `tools/verify/`, `tests/fixtures/corpus/`.

`organon/corpus/pipeline.py` calls `require_cited_passages_kept` before it writes the new tree. A re-import that removes a cited passage fails, and the error names the passage.

## 4. Frameworks and libraries

No new package: `unicodedata` and `difflib` of the standard library.

## 5. Files to create or change

```text
organon/corpus/citations.py  organon/corpus/cards.py  organon/corpus/outline.py (card_summary)
organon/ops/cards.py
organon/store/migrations/0510_unit_cards.sql
tests/unit/corpus/test_citations.py
tests/integration/test_unit_cards_api.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_citations.py::test_exact_quote_matches_with_position` | `"de cuyo nombre"` in a known text gives `match` true and the right offset |
| `test_citations.py::test_case_diacritics_and_spaces_are_folded` | `"VIVIA   un\nhidalgo"` matches `"vivía un hidalgo"` |
| `test_citations.py::test_near_miss_gives_best_position_and_similarity` | `"En un lugar de la Castilla"` against the first paragraph gives `match` false, position 0, similarity at least 0.7 |
| `test_citations.py::test_short_quote_never_matches` | A 5-character quote gives `match` false |
| `test_citations.py::test_position_maps_back_to_original_offsets` | With a combining accent before the match, the position is in original characters |
| `test_unit_cards_api.py::test_one_bad_citation_rejects_card_and_lists_field` | Two citations, the second bad: 422 with field `citations[1].quote`; no row in `unit_card` |
| `test_unit_cards_api.py::test_latest_card_in_outline` | Two cards: `get_outline` with cards shows the second summary |
| `test_unit_cards_api.py::test_citation_outside_unit_rejected` | A passage of another unit that is not a prerequisite gives `citation_outside_unit` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S05B`, `serve.sh start`, then SEED_SUBJECT and SEED_CORPUS of [protocol §7.3](../verification-protocol.md#73-seeds), saved to files and run in order:

```bash
cat > "$WORK/SEED_SUBJECT.json" <<'JSON'
{"steps": [
  {"op": "create_subject", "body": {"title": "Spanish", "language": "es"}, "save": {"subject": ".subject_id"}}
]}
JSON
cat > "$WORK/SEED_CORPUS.json" <<'JSON'
{"steps": [
  {"op": "add_source", "body": {"subject_id": "${subject}", "file_path": "${PWD}/tests/fixtures/corpus/es-quijote.md", "type": "text", "language": "es", "title": "Don Quijote, capítulos 1 a 3"}, "save": {"source": ".source_id", "job": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "${job}"}, "until": ".state == \"done\"", "timeout_s": 300},
  {"op": "get_outline", "body": {"subject_id": "${subject}", "source_id": "${source}"}, "expect": "[.. | objects | select(.is_leaf == true)] | length >= 3",
   "save": {"leaf1": "[.. | objects | select(.is_leaf == true)][0].unit_id", "leaf2": "[.. | objects | select(.is_leaf == true)][1].unit_id"}},
  {"op": "get_unit", "body": {"subject_id": "${subject}", "unit_id": "${leaf1}", "format": "passages"}, "save": {"p1": ".passages[0].passage_id"}},
  {"op": "get_unit", "body": {"subject_id": "${subject}", "unit_id": "${leaf2}", "format": "passages"}, "save": {"p2": ".passages[0].passage_id", "q2": ".passages[0].text[0:30]"}}
]}
JSON
run_val.sh VAL_DEV_S05B_0.1 -- "apiseq.py $WORK/SEED_SUBJECT.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S05B_0.2 -- "apiseq.py $WORK/SEED_CORPUS.json --vars $EVIDENCE/vars.json"
api() { curl -s -X POST -H 'content-type: application/json' -d "$2" -w '\n%{http_code}' "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
export -f api
export SUBJECT=$(jq -r .subject $EVIDENCE/vars.json) P1=$(jq -r .p1 $EVIDENCE/vars.json) P2=$(jq -r .p2 $EVIDENCE/vars.json) L1=$(jq -r .leaf1 $EVIDENCE/vars.json)
```

In this step, `api` prints the body, a new line and the HTTP status, so that each VAL checks both. `head -n -1` gives the body; `tail -1` gives the status.

```gherkin
Scenario: VAL_DEV_S05B_1 An exact quote matches and gives its position
  # covers: SYS_STUDY_VerifyCitation
  Given the first passage of chapter 1
  When the agent verifies the quotes Q1, Q2 and Q3
  Then each one matches, with a position of 0 or more and similarity 1
  And Q1 has the position of "En un lugar" in the passage text
```

```bash
run_val.sh VAL_DEV_S05B_1 -- "for q in 'En un lugar de la Mancha' 'de cuyo nombre no quiero acordarme' 'no ha mucho tiempo que vivía un hidalgo'; do R=\$(api verify_citation \"\$(jq -n --arg s $SUBJECT --arg p $P1 --arg q \"\$q\" '{subject_id: \$s, passage_id: \$p, quote: \$q}')\"); test \"\$(tail -1 <<<\"\$R\")\" = 200 && head -n -1 <<<\"\$R\" | jq -e '.match == true and .position >= 0 and .similarity == 1' || exit 1; done; T=\$(curl -sf -X POST -H 'content-type: application/json' -d '{\"subject_id\": \"$SUBJECT\", \"passage_id\": \"$P1\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/get_passage | jq -r .text); I=\$(python -c 'import sys; print(sys.argv[1].index(\"En un lugar\"))' \"\$T\"); api verify_citation '{\"subject_id\": \"$SUBJECT\", \"passage_id\": \"$P1\", \"quote\": \"En un lugar de la Mancha\"}' | head -n -1 | jq -e --argjson i \$I '.position == \$i'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S05B_2 A near miss gives no match, the best position and a similarity
  # covers: SYS_STUDY_VerifyCitation
  Given the first passage of chapter 1
  When the agent verifies the wrong quote QBAD "En un lugar de la Castilla"
  Then the response has match false, a position of 0 or more, a similarity from 0.6 to less than 1, and the best match text starts with "En un lugar de la"
```

```bash
run_val.sh VAL_DEV_S05B_2 -- "R=\$(api verify_citation '{\"subject_id\": \"$SUBJECT\", \"passage_id\": \"$P1\", \"quote\": \"En un lugar de la Castilla\"}'); test \"\$(tail -1 <<<\"\$R\")\" = 200 && head -n -1 <<<\"\$R\" | jq -e '.match == false and .position >= 0 and .similarity >= 0.6 and .similarity < 1 and (.best_match_text | startswith(\"En un lugar de la\"))'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S05B_3 A card with good citations is stored with the unit
  # covers: SYS_STUDY_UnitCard
  Given the first leaf unit of chapter 1
  When the agent writes a card with a summary, two key terms, no prerequisites, two citations and one idea unit with a citation
  Then the response has a card id and the match position of each citation
  And get_unit_card returns the same summary, key terms and idea unit
  And the outline with cards shows the summary on the unit
```

```bash
cat > "$WORK/card.json" <<JSON
{"subject_id": "$SUBJECT", "unit_id": "$L1", "summary": "Presentación del hidalgo y de su lugar.",
 "key_terms": [{"term": "hidalgo"}, {"term": "lanza en astillero", "definition": "lanza guardada en su soporte"}],
 "prerequisites": [],
 "citations": [{"passage_id": "$P1", "quote": "En un lugar de la Mancha"}, {"passage_id": "$P1", "quote": "de cuyo nombre no quiero acordarme"}],
 "idea_units": [{"text": "El hidalgo vive en un lugar de la Mancha.", "citations": [{"passage_id": "$P1", "quote": "no ha mucho tiempo que vivía un hidalgo"}]}]}
JSON
run_val.sh VAL_DEV_S05B_3.1 -- "R=\$(api put_unit_card \"\$(cat $WORK/card.json)\"); test \"\$(tail -1 <<<\"\$R\")\" = 200 && head -n -1 <<<\"\$R\" | jq -e '(.card_id | length) > 0 and (.citations | length) == 2 and (.citations | all(.match_position >= 0)) and (.idea_units | length) == 1'"
run_val.sh VAL_DEV_S05B_3.2 -- "api get_unit_card '{\"subject_id\": \"$SUBJECT\", \"unit_id\": \"$L1\"}' | head -n -1 | jq -e '.summary == \"Presentación del hidalgo y de su lugar.\" and (.key_terms | map(.term)) == [\"hidalgo\", \"lanza en astillero\"] and .idea_units[0].text == \"El hidalgo vive en un lugar de la Mancha.\" and (.idea_units[0].citations | length) == 1'"
run_val.sh VAL_DEV_S05B_3.3 -- "api get_outline '{\"subject_id\": \"$SUBJECT\", \"with_cards\": true}' | head -n -1 | jq -e '[.. | objects | select(.unit_id == \"$L1\")][0].card_summary == \"Presentación del hidalgo y de su lugar.\"'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S05B_4 A card with a failed citation is rejected with a typed error per citation
  # covers: SYS_STUDY_UnitCard, SYS_STUDY_VerifyCitation
  Given the first leaf unit
  When the agent writes a card whose second citation has the quote QBAD and whose idea unit cites an unknown passage
  Then the status is 422, the errors list citation_mismatch at citations[1].quote and unknown_passage at idea_units[0].citations[0].passage_id
  And the latest card is still the card of VAL_DEV_S05B_3
```

```bash
jq '.summary = "rejected" | .citations[1].quote = "En un lugar de la Castilla" | .idea_units[0].citations[0].passage_id = "p-0000000000000000"' "$WORK/card.json" > "$WORK/card_bad.json"
run_val.sh VAL_DEV_S05B_4.1 -- "R=\$(api put_unit_card \"\$(cat $WORK/card_bad.json)\"); test \"\$(tail -1 <<<\"\$R\")\" = 422 && head -n -1 <<<\"\$R\" | jq -e '(.errors | map(select(.code == \"citation_mismatch\" and .field == \"citations[1].quote\")) | length) == 1 and (.errors | map(select(.code == \"unknown_passage\" and .field == \"idea_units[0].citations[0].passage_id\")) | length) == 1 and (.errors | length) == 2'"
run_val.sh VAL_DEV_S05B_4.2 -- "api get_unit_card '{\"subject_id\": \"$SUBJECT\", \"unit_id\": \"$L1\"}' | head -n -1 | jq -e '.summary == \"Presentación del hidalgo y de su lugar.\"'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S05B_5 The tests pass
  # covers: SYS_STUDY_VerifyCitation, SYS_STUDY_UnitCard
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S05B_5 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- The citation check inside `add_items` (S06B calls `verify_citations`).
- The use of idea units in a recall (S09B).
- A view of cards in the browser (the Corpus section of S03E shows `card_summary` from the outline).
