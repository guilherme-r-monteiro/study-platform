# Implementation slices and open questions

Each slice is independently shippable and testable. Each slice keeps the PSCPP installation working. The order puts the tool surface for Claude early, because it makes every later slice easier to drive and to check.

## Slices

| # | Slice | Delivers | Test that proves it | Depends on |
|---|---|---|---|---|
| 1 | Store foundation | `study/store`: connection, `study_migration` track, backup before migration with integrity check, `migration_audit` | Unit tests on a temporary database: backup exists and passes the check; legacy `migracao` unchanged | none |
| 2 | Workspace and manifest | `workspace.toml`, `subject.toml` schema, PSCPP manifest that points to current paths, `subject.list`, `subject.describe` | Invalid manifest gives a typed error; PSCPP manifest loads with the real paths in a fixture | 1 |
| 3 | Operation registry and CLI | Registry, `study` CLI with JSON output, `query.readonly` | CLI output matches the output schema; a write statement in `query.readonly` is rejected | 2 |
| 4 | MCP server | MCP server generated from the registry (stdio) | MCP tool list equals the registry; one call per tool on a fixture database | 3 |
| 5 | Generic views over PSCPP | Phase A views (`unit`, `passage`, `topic`, `item`, `attempt`, and others) | Row counts of views equal the legacy tables on the test fixture; ids are unique in `item`, `attempt` and `item_schedule`; no NULL `item_id` in `attempt` and `item_schedule` | 1 |
| 6 | Read operations on PSCPP | `unit.read`, `unit.tree`, `topic.list`, `performance.tree`, `activity.recent`, `plan.today` (legacy plan) | Contract tests: same numbers as `pscpp/desempenho.py` and `pscpp/agenda.py` | 3, 5 |
| 7 | Session time measurement | `session_activity` with heartbeats, idle timeout, `session.log_manual` | Unit tests on active-seconds rules; existing session routes still pass | 1 |
| 8 | Time budget planner | `time_budget`, estimates, adherence and correction ratios, day fill, `plan.project`, `budget.set` | Pure-function tests per rule; with no budget the plan equals the legacy plan | 6, 7 |
| 9 | Planner on screen | Budget editor and minutes per task on the Planning screen | API test; manual check on the test server (port 8766, copy of the database) | 8 |
| 10 | New subject creation | `subject.create` with generic tables; `markdown` and `plain_text` ingestors; `corpus.ingest` job | Ingest of a fixture folder gives the expected units and passages | 2, 3 |
| 11 | Generic items and FSRS review | `item_kind` plugins `flashcard`, `cloze`, `mcq`; `item.create_batch`; `review.next`, `review.answer` | FSRS state after a fixed sequence of ratings; draft items are not served before approval | 10 |
| 12 | Search and linking for new subjects | `corpus.search` (BM25 + embeddings) and `Linker` for new subjects; `glossary_csv` | Known query returns the expected passage in the top 3 on a fixture corpus | 10 |
| 13 | Practice tests and grading queue | `test.*`, `free_text` kind, `pending_grade`, `grade.pending`, `grade.submit` | Exact kinds graded at once; free-text attempt waits until `grade.submit` | 11 |
| 14 | Subject switcher in the web UI | Subject selector; screens read the active subject | PSCPP screens unchanged with PSCPP active (existing API tests) | 6, 10 |
| 15 | Language-learning plugins | `word_list` ingestor, `listening`, `speaking`, `WordLookup` | Fixture word list → flashcards; listening answer graded with fuzzy match | 11, 12 |
| 16 | Generic audio pipeline | Transcription language from the manifest; generic scan and windows | Fixture transcript windows equal the R1 rules; PSCPP naming rules only in the PSCPP plugin | 10 |
| 17 | Skills | `generate-items`, `grade-pending`, `study-plan`, `new-subject` skills on top of the tools | Dry run on a fixture subject | 4, 11, 13 |
| 18 to 25 | Phase C storage flip, one slice per group | Disputes, reading, sessions, cycles, schedule and attempts, items, units and passages, recordings | Per group: counts and checksums equal; ids unique; legacy routes still pass through compatibility views; a row written through a compatibility view is read back through the dependent legacy views (`atividade`, `gravacao_unica`) | 6 and the slice that ports the group |
| 26 | PSCPP plugin package | Remaining `pscpp/` code moves to `subjects/pscpp` | Full existing test suite passes from the new location | 18 to 25 |

Slices 1 to 9 give value to the current PSCPP learner without any new subject. Slices 10 to 15 give the Spanish subject. Slices 18 to 26 can wait without blocking new subjects.

## Open questions for the user

1. **Spanish goal.** What level and what date (for example, CEFR B1 by a date)? What is the learner's native language for the cards: Portuguese?
2. **Spanish corpus.** Which material: own notes, a course, graded readers, a word-frequency list? Some material has copyright; it stays local, as with PSCPP.
3. **Who uses the Spanish subject.** The same family member, or another learner? The design has one learner per workspace. More learners need user accounts and a password, which the platform does not have today.
4. **Time budget.** Is a budget per weekday enough, or is a weekly total with free days better?
5. **Plan versus PSCPP cycles.** Must the PSCPP learner keep the current plan in cycles per day until the exam, or try the minutes plan now? The design keeps the current plan until a budget is set.
6. **Item generation without Claude Code.** For a public release, must the platform also call an LLM API (with the user's own key) to generate and grade items? The design today has no LLM call inside the platform.
7. **Public name and license.** What name for the public project and package (the design uses `study` as a working name)? Which license (MIT, Apache-2.0, AGPL-3.0)?
8. **Screen language.** Must the web UI support more than one language (Portuguese and English), or stay in Portuguese for now?
9. **Storage flip.** Is the Phase C flip of the PSCPP database wanted before the exam (November 2027), or only after it? The design works with the PSCPP data behind views for as long as needed.
10. **MCP client.** Will Claude use the tools only from Claude Code on the same computer, or also from Claude Desktop or the phone? This decides if the MCP server needs an HTTP transport in addition to stdio.
