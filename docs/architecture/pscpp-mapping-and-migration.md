# PSCPP mapping and migration path

This document maps each current PSCPP feature to the new structure. It then gives the migration path. At every step, the existing PSCPP installation and its database keep working, with no data loss.

Satisfies: `SYS_STUDY_LegacyCompatibility`, `SYS_STUDY_StableIds`, `SYS_STUDY_BackupBeforeMigration`, `SYS_STUDY_LegacyPlanFallback`, `SYS_STUDY_DatabasePerPath`, `SYS_STUDY_ReadOnlySources`. Components: `CMP_LegacyBridge`, `CMP_PscppParts`, `CMP_Store`.

## 1. What is generic and what is PSCPP-specific

| Part | Generic already | PSCPP-specific |
|---|---|---|
| Unit axis (section → paragraph), activity view, unit state | Model and SQL | Names in Portuguese; chapter is a text column |
| FSRS review (`pscpp/revisao.py`) | Scheduling and priority | Item origins `SP` and `IA`; class difficulty in priority |
| Review cycles with recall (`pscpp/agenda.py`) | Interval and priority formulas | Exam date, "Matéria Nova" weight, class difficulty, spreadsheet history |
| Reader, reading time, record on a unit | Behavior | Read-state colors from PowerPoint |
| Audio scan, transcription, windows, links (R1 to R4) | Pipeline | Portuguese language, file naming rules for topics, Windows folders |
| Practice tests, disputes, performance drill-down | Behavior | Five-option questions, "Anexo 2-A" outline, course spreadsheet |
| Hybrid search (`scripts/search.py`) | BM25 + embeddings + RRF | EN↔PT glossary, page labels of specific books |
| Question generation skill (`skill/SKILL.md`) | Generate and verify blind | Exam style rules, Windows paths, source codes |

## 2. Feature map

| Current feature | Current location | New place | Kind of change |
|---|---|---|---|
| Review cycle schedule ("giros") | `pscpp/agenda.py`, `giro_topico`, `giro_evento`, `giro_escala`, `agenda` | `engine/cycles`, `planner/`; tables `topic`, `cycle_event`, `plan_snapshot` | Generalize names; formulas stay |
| Active recall at cycle end | `giro_evento.recall`, `avaliacao` | `cycle_event.recall`, `rating` | Rename only |
| Implicit cycles from free study | `pscpp/atividade.py` | `engine/activity` | Generalize |
| Capacity in cycles per day | `agenda.capacidade` | Fallback in `planner/` when no budget | Kept as fallback |
| Planning screen (60-day queue, simulation) | `/api/planejamento` | `plan.project` operation + screen | Adds minutes |
| Class difficulty (Rasch) | `pscpp/dificuldade.py`, `scripts/dificuldade.py`, migration 004 | PSCPP catalog part (`CMP_PscppParts`): `IntervalModifier`, `PriorityModifier` | Moves to plugin |
| "Matéria Nova" weight | `config.PADRAO["peso_materia_nova"]` | PSCPP catalog part (`CMP_PscppParts`): `PriorityModifier` | Moves to plugin |
| Exam date | `config.PADRAO["data_prova"]` | Manifest `goal.target_date` | Moves to manifest |
| Algorithm parameters | `config.PADRAO`, `parametro` | `param` + defaults per plugin | Key map from Portuguese to English names |
| Bibliography from PowerPoint, read-state colors | `pscpp/bibliografia.py`, migration 011 | PSCPP catalog part (`CMP_PscppParts`): `SourceIngestor` | Moves to plugin |
| Books without PowerPoint | `pscpp/livros.py` | `pdf_text` ingestor + PSCPP rules | Split generic and PSCPP |
| Corpus ingestion with OCR and two columns | `scripts/ingest.py`, `catalogo.json` | `pdf_text` ingestor; catalog → `source` table | Generalize |
| Search index | `indice/base.sqlite`, `scripts/search.py`, `pscpp/indice.py` | `corpus.search`, `Linker` plugins; index path in manifest | Generalize |
| EN↔PT glossary | `traducao/glossario.csv`, `scripts/glossario.py` | `glossary_csv` plugin (search expansion and `WordLookup`) | Generalize |
| Reader, maturity matrix | `pscpp/matriz.py`, `/api/matriz`, `/api/biblio/secao` | `unit.read`, `unit.tree`, `unit.state` + reader screen | Generalize |
| Reading time | `leitura`, `POST /api/leitura` | `reading` + session heartbeat | Generalize |
| Record on a unit | `pscpp/gravar.py`, `gravacao_secao` | `recording_unit` with `link_origin = direct` | Generalize |
| Audio scan and topic link by file name | `pscpp/audio.py` | Generic scan + PSCPP catalog part for naming rules | Split |
| Local transcription (faster-whisper) | `pscpp/audio.py`, `pscpp/transcritor.py` | Generic job; language from manifest | Generalize |
| Remote GPU transcription | `pscpp/remoto.py`, `scripts/transcritor_gpu.py` | Generic job worker | Generalize |
| Transcript windows (R1) | `pscpp/trechos.py`, `janela` | `recording_window` | Rename |
| Recording × book coverage, calibration (R2) | `pscpp/cobertura.py`, `trecho_fonte`, `trecho_fonte_aval` | `Linker` (embedding) + coverage operation | Generalize |
| Recording × questions (R3) | `pscpp/ligacao.py` | `Linker` | Generalize |
| Audio clips as cards (R4) | `pscpp/cards.py`, `trecho`, `card` | Item kind `audio_clip`, origin `derived` | Generalize |
| Mixed FSRS review (R5) | `pscpp/revisao.py`, `card_estado`, `card_revisao` | `engine/fsrs`, `item_schedule`, `attempt` | Generalize |
| Archive consolidation report (R7) | `scripts/acervo_r7.py` | Stays a PSCPP script | No change |
| Practice tests in the browser | `pscpp/questoes.py`, `/api/simulados`, `/api/resolver` | `test.*` operations + screen | Generalize |
| Practice batches (wrong 5, new 3, right 1 to 3) | `questoes.selecionar_pratica` | `review.next` with a practice policy | Generalize |
| Dispute queue | `pscpp/feedback.py`, migration 002 | `item_dispute`: the learner excludes or restores an item; a correction of a course or setup item is made in the blueprint at the next setup update | Rename; the queue is no longer read during study |
| Performance drill-down (source or outline) | `pscpp/desempenho.py` | `performance.tree`, `performance.series` | Generalize; outline optional |
| Mastery per topic | `scripts/dominio.py` | `engine/performance` | Generalize |
| Import of spreadsheet history | `pscpp/giros.py`, `scripts/desempenho.py` | PSCPP catalog part (`CMP_PscppParts`): `HistoryImporter` | Moves to plugin |
| Course answer keys extraction | `scripts/extrair_gabaritos.py` | PSCPP script, outside the platform core | No change |
| Question generation with blind verification | `skill/SKILL.md`, `scripts/simulado.py`, `questoes/prompts/` | Setup action: the skill writes items into the PSCPP blueprint item bank; `path.apply` loads them. PSCPP style file stays | Becomes setup |
| PDF of generated tests | `gerador_pdf/` | PSCPP script, outside the platform core | No change |
| Legacy dashboard | `painel/` | Removed after the platform covers it | Later |
| Access by Tailscale only, no password | `CLAUDE.md`, `pscpp/web/app.py` | Same rule for all learning paths | No change |
| Test database by environment variable | `PSCPP_DB`, `PSCPP_INDICE`, `PSCPP_PORTA`, `PSCPP_TRANSCREVER` | `STUDY_*` variables; `PSCPP_*` stay as aliases | Alias |

## 3. Table map (PSCPP database)

| Generic name | PSCPP source tables | Note |
|---|---|---|
| `source` | `catalogo.json`, `biblio_arquivo` | New table, filled by a sync operation from the catalog |
| `unit` | `biblio_secao` (leaf), `biblio_secao.capitulo` (chapter label) | Same ids |
| `passage` | `biblio_paragrafo` | Same ids |
| `outline_node`, `outline_unit` | `edital`, `questao.edital` | |
| `topic`, `topic_unit` | `giro_topico`, `topico_secao` | Spreadsheet cycle count and last date become topic columns `imported_cycles`, `imported_last` |
| `item` | `questao` (kind `mcq`), `card` with `tipo = 'AUDIO'` and its `trecho` clip (kind `audio_clip`) | Origin `SP` → `course`, `IA` → `ai`, audio → `derived` |
| `item_unit` | `questao_secao` | |
| `item_dispute` | `questao_invalida`, `questao_feedback` | |
| `item_schedule` | `card`, `card_estado` | Keyed by item id: `card.ref` for `SP` and `IA`, `audio:<card.ref>` for `AUDIO` |
| `attempt` | `resposta`, `card_revisao` | Context from `resposta.origem` and `sessao.tipo` |
| `session` | `sessao`, `sessao_estudo` | |
| `cycle_event` | `giro_evento` | |
| `reading` | `leitura` | |
| `recording`, `transcript`, `recording_window`, `recording_unit` | `gravacao`, `transcricao`, `janela`, `gravacao_secao`, `biblio_ouvido` | |
| `param` | `parametro` | Key map in a fixed table |
| `plan_snapshot` | `agenda` | |

### Ids of tables with more than one source

`item`, `attempt` and `item_schedule` merge legacy tables with separate id spaces. Their ids are namespaced text, so that each id is unique and each join is correct.

| Generic table | Legacy row | Generic id | Generic `item_id` |
|---|---|---|---|
| `item` | `questao` | `questao.id` (for example `SP223-01`, `IA-006-01`) | |
| `item` | `card` with `tipo = 'AUDIO'`, clip from `trecho` through `card.trecho` | `audio:<card.ref>` (`card.ref` is `chave\|início\|fim`) | |
| `attempt` | `resposta` | `resposta:<resposta.id>` | `resposta.questao` |
| `attempt` | `card_revisao` | `card_revisao:<card_revisao.id>` | item id of `card_revisao.card` |
| `item_schedule` | `card` + `card_estado` | none: the key is `item_id` | `card.ref` for `SP` and `IA`, `audio:<card.ref>` for `AUDIO` |

Question ids have no colon, so they do not collide with the prefixed ids. `trecho.id` is not an item id: a new cut of a recording deletes and inserts the `trecho` rows again with new ids. `card.ref` is stable, and an AUDIO card stays, with `trecho = NULL` and its review history, after its clip is gone. Phase C copies keep the same ids. New rows in new learning paths use the same text id column.

## 4. Migration path

The path has three phases. Each step is a release that the learner can use. Each step can stop for weeks without harm.

```mermaid
flowchart LR
    a[Phase A: register and read through views] --> b[Phase B: new features in new tables]
    b --> c[Phase C: flip storage per group]
    c --> d[PSCPP code moves into CMP_PscppParts]
```

### Safety rules for every step

1. **Backup first.** Before a migration runs, the store copies the database with the SQLite online backup API to `backups/<name>-<timestamp>.sqlite` and runs `PRAGMA integrity_check` on the copy. If the check fails, the migration does not run.
2. **Separate migration track.** New migrations live in `study/store/migrations/` and are recorded in a new table `study_migration`. The legacy table `migracao` and the folder `pscpp/migracoes/` stay unchanged, so the legacy code keeps its own track.
3. **Additive only in phases A and B.** No legacy table is altered, renamed or dropped.
4. **Audit.** Each migration writes row counts of the touched tables before and after to `migration_audit`.
5. **Contract tests.** For each group, a test builds a fixture database with the legacy code (`testes/apoio.py`) and checks that the new engine gives the same numbers as the legacy functions: agenda order and intervals, performance per node, review priority.
6. **No delete of legacy data in the same release that copies it.** A legacy table is dropped only in a later release, after the learner confirms, or never.

### Phase A: register PSCPP and read through views

1. Add the workspace registry and a PSCPP manifest. The manifest points to the current paths: `desempenho/desempenho.sqlite`, `indice/base.sqlite`, `fontes/`, `bibliografia_ppt/`, audio folders. No file moves.
2. Add generic **views** with the generic names over the legacy tables (section 3). The views are read-only.
3. The new engine and the tool surface read the PSCPP learning path through the views. All writes for PSCPP still go through the current `pscpp/` code and routes.
4. Result: the new engine, planner and progress operations run on the real PSCPP data, with zero change to stored data.

### Phase B: new features in new tables

1. Add new tables only: `time_budget`, `plan_snapshot`, and session heartbeats in a new `session_activity` table.
2. The planner with time budget works on PSCPP. With no budget, it gives the same plan as `pscpp/agenda.py` (contract test).
3. New learning paths use real generic tables from the start. The same engine code runs on both, because PSCPP exposes the same names as views.

### Phase C: flip the storage, one group at a time

Groups, in order of risk (lowest first): disputes, reading, sessions, cycles, item schedule and attempts, items, units and passages, recordings.

For each group:

1. Create the generic tables under temporary names, copy the rows, and verify counts and a checksum per table.
2. In one transaction, drop the generic read views of the group and every legacy view or trigger that reads a table of the group (for example `atividade` and `gravacao_unica`). Then rename the legacy tables to `legacy_<name>` and rename the new tables to the generic names.
3. In the same transaction, create **compatibility views** with the old Portuguese names over the new tables, with `INSTEAD OF` triggers for the writes that `pscpp/` code still does. Then create the dropped legacy views and triggers again from their SQL, so that they read the compatibility views. The legacy code keeps working.
4. Port the `pscpp/` routes of the group to the new services. Remove the triggers when no legacy code writes to the group.
5. Keep the `legacy_<name>` copy until the learner approves its removal.

SQLite 3.26 and later rewrites view and trigger references on `ALTER TABLE ... RENAME`. A dependent view that is not dropped stays bound to `legacy_<name>` and stops seeing new rows, with no error. Step 2 prevents this.

The contract test of each group checks these points:

- Ids are unique in each generic table.
- A row written through a compatibility view is read back through each dependent legacy view, such as `atividade` or `gravacao_unica`.

A failed step rolls back its transaction. The backup from rule 1 restores any other failure.

### Non-database data

| Data | Path today | Path after migration |
|---|---|---|
| Search index | `indice/base.sqlite` | Same file, path in the manifest |
| Converted sources | `fontes/*.md` | Same files, path in the manifest |
| PowerPoint copies | `bibliografia_ppt/` | Same folder, path in the manifest |
| Audio | folders in `pastas_audio` | Same folders, read only, paths in the manifest |
| Course material | `questoes/gabaritos/`, `desempenho/curso/` | Same, outside git |

Nothing outside the database moves. The `.gitignore` rules stay.
