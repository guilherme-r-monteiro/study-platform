# Migration of the existing installation

The existing installation (`pscpp/`, `painel/`, `scripts/`, the database `desempenho/desempenho.sqlite`, the index `indice/base.sqlite` and the converted sources `fontes/`) is in daily use.
It must keep working at every step of the change, with no data loss.
This is a constraint on the work, not a system requirement. So no component exists for it: the steps below use `CMP_Store` (migrations, backup) and the normal services.

Decision: [0004](../decisions/0004-evolve-in-place-with-views.md).

## 1. Rules for every step

1. **Two programs, one database file.** The existing server keeps its port and its code. The new server (`organon serve`) runs on its own port until the switch in §4. SQLite in WAL mode lets both read; each write uses a busy timeout.
2. **Backup first.** Before a migration, the store copies the database with the SQLite online backup API and runs `PRAGMA integrity_check` on the copy. A failed check stops the migration.
3. **Separate migration tracks.** New migrations are recorded in `organon_migration`. The existing table `migracao` and the folder `pscpp/migracoes/` stay as they are.
4. **Additive first.** Phases A and B add views and tables. They change no existing table.
5. **Audit.** Each migration writes the row counts of the tables that it touches, before and after, to `migration_audit`.
6. **Contract tests.** For each group of tables, a test builds a fixture database with the existing code (`testes/apoio.py`) and checks that the new services give the same numbers as the existing functions.
7. **No delete in the release that copies.** A legacy table is removed only in a later release, after the learner agrees, or never.

## 2. Phases

```mermaid
flowchart TB
    a[Phase A: register the existing database as a subject; read it through views] --> b[Phase B: new features write new tables only]
    b --> s[Switch: the new interface covers the daily use; it moves to the main port]
    s --> c[Phase C: copy each group of tables into the new tables, with compatibility views]
    c --> r[Retire the existing code, module by module]
```

### Phase A: read through views

1. `registry.json` registers the existing database as one subject. Its folder settings point to the current paths. No file moves.
2. Migrations add read-only views with the new names over the existing tables (§3).
3. The new services read the existing subject through the views. All writes for it still go through `pscpp/`.
4. Result: outline, search, progress and the plan of the new platform run on the real data, with no change to stored data.

### Phase B: new tables

1. New features write new tables only: `time_target`, `activity`, `unit_schedule`, `prepared_session`, `plan_day`, `item_flag`, `grade`, `unit_card`, `citation`, `narration`.
2. New subjects use the new tables from the start. The same service code runs on both, because the existing subject shows the same names through views.
3. The existing subject keeps its current agenda until the learner asks to move it to the FSRS unit recall (learner decision of 2026-12-06). The move is an action in the web interface. It seeds the FSRS state of the units of each topic from each recorded review cycle with a recall; the recall percentage maps to a rating. The switch of §4 does not move it.

### Switch

When the new interface covers each section that the learner uses each day, `plataforma.bat` starts `organon serve` on the main port, and the existing server moves to another port for the screens that are not yet ported.
The learner decides the date. The switch is one line in `plataforma.bat`, so it is reversible.

### Phase C: copy, one group at a time

Groups, lowest risk first: flags, reading and sessions, schedules and inputs, items, units and passages, recordings.

For each group:

1. Create the new tables under temporary names, copy the rows, and check the counts and a checksum per table.
2. In one transaction: drop the read views of the group and each existing view or trigger that reads a table of the group (for example `atividade`, `gravacao_unica`); rename the existing tables to `legacy_<name>`; rename the new tables to their names.
3. In the same transaction: create compatibility views with the old names over the new tables, with `INSTEAD OF` triggers for the writes that `pscpp/` still does; create the dropped views and triggers again from their SQL.
4. Port the routes of the group to the new services. Remove the triggers when no existing code writes to the group.
5. Keep `legacy_<name>` until the learner agrees to its removal.

SQLite 3.26 and later rewrites view and trigger references on `ALTER TABLE ... RENAME`. A dependent view that is not dropped stays bound to `legacy_<name>` and stops seeing new rows, with no error. Step 2 prevents this.

## 3. Table map

| New table | Existing tables | Note |
|---|---|---|
| `source` | `catalogo.json`, `biblio_arquivo`, `gravacao` | Books and slides from the catalog; course recordings as audio sources |
| `unit` | `biblio_secao` (leaf), chapter text column (parent) | Same ids, with a prefix |
| `passage` | `biblio_paragrafo`, `janela` | Book paragraphs; transcript windows of recordings |
| `item` | `questao` (type `choice@1`), `card` of kind audio (type `audio-clip@1`) | `origin = imported` for course questions; `origin = agent` for generated questions |
| `item_schedule` | `card`, `card_estado` | Keyed by item id |
| `input`, `grade` | `resposta`, `card_revisao` | `context` from `resposta.origem` and the session kind; the grade is `rule` or `self` |
| `item_flag` | `questao_invalida`, `questao_feedback` | |
| `session`, `activity` | `sessao`, `sessao_estudo`, `leitura` | |
| `unit_schedule` | seeded from `giro_evento` and `topico_secao` | Phase B, step 3 |
| `plan_day` | `agenda` | |
| `param` | `parametro` | Fixed key map |

Ids that come from more than one existing table are namespaced text (for example `resposta:<id>`, `card_revisao:<id>`), so that each id is unique and each join is correct.

## 4. What is kept, changed or removed

| Existing part | Decision | New place |
|---|---|---|
| `scripts/ingest.py`, `pscpp/livros.py` | Changed | `pdf` ingestor and structure detection ([corpus-pipeline.md](corpus-pipeline.md)) |
| `pscpp/bibliografia.py` (slide text) | Changed | A generic `pptx` ingestor; the slide colors stay in the existing installation |
| `scripts/search.py`, `pscpp/indice.py` | Changed | Index and search on units, with a new model and the prefix |
| `pscpp/trechos.py`, `pscpp/cards.py` | Changed | `media` ingestor, topic cuts, `audio-clip` item type |
| `pscpp/cobertura.py`, `pscpp/nivel2.py`, `pscpp/ligacao.py` | Changed | `related_units` and citations; the guess of chapters from exam questions is removed |
| `pscpp/audio.py`, `pscpp/transcritor.py`, `pscpp/remoto.py` | Kept, made generic | Transcriber; the topic number in file names becomes subject data |
| `pscpp/revisao.py` | Changed | Scheduler (FSRS for items) |
| `pscpp/agenda.py`, `pscpp/atividade.py` | Changed | Planner and unit recall; the fixed interval scale and the implicit cycles are removed for new subjects |
| `pscpp/questoes.py` | Changed | Session builder and the `choice` item type |
| `pscpp/feedback.py` | Changed | Flags |
| `pscpp/desempenho.py`, `scripts/dominio.py` | Changed | Progress |
| `pscpp/matriz.py` | Removed after the switch | Corpus and Progress sections |
| `pscpp/gravar.py` | Changed | Recorder of the input views |
| `pscpp/dificuldade.py`, `scripts/dificuldade.py` | Kept in the existing installation only | No requirement asks for class difficulty in the core |
| `pscpp/giros.py`, `scripts/desempenho.py`, `scripts/extrair_gabaritos.py` | Kept in the existing installation only | Imports from files of one course |
| `pscpp/web/app.py`, `pscpp/web/static/` | Changed, section by section | New web modules; the playback bar, reader and recorder move over |
| `painel/` | Removed after the switch | Progress section |
| `skill/`, `scripts/simulado.py`, `questoes/prompts/` | Changed | The agent writes items through `add_items`; the prompts become part of the agent guide of that subject |
| `gerador_pdf/` | Kept in the existing installation only | Not a platform feature |

## 5. Data outside the database

| Data | Path today | After the change |
|---|---|---|
| Converted sources | `fontes/*.md` | Read by the `pdf` ingestor of the existing subject as a ready text layer; files stay |
| Search index | `indice/base.sqlite` | Used by the existing code until the new index of the subject is built and tested |
| Slide copies, audio folders | Folders outside the repository | Registered as sources by path; read only; never moved |
| Course material | `questoes/gabaritos/`, `desempenho/curso/` | Same; outside git |
