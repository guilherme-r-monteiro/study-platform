# S02D: Plugin host: install, confirmation, enable per path, catalog, plugin workers

Wave 3. Model class: strong model (process isolation and install rules). Size: L. Slice: 2.

## 1. Goal

Let an agent install a plugin through the API with the same checks as the kit, and enable it for one named path.
A plugin with a server part waits for a confirmation of the learner in the web interface before it can be enabled (learner decision of 2026-12-06, [decision 0016](../../decisions/0016-plugin-isolation.md)).
Give the item-type catalog of a path, store the device and service needs of each item type, and run server parts in worker processes with limits.

- System requirements delivered: `SYS_STUDY_PluginInstall`, `SYS_STUDY_ItemTypeCatalog`, `SYS_STUDY_DeviceNeeds` (stored needs and the `can_run` rule; S07B uses the rule in the session builder).
- Acceptance scenarios moved forward: `VAL_STUDY_PracticeWithFeedback` (contract part).

## 2. Depends on

| Step | What it gives |
|---|---|
| S02A | Manifest loader, `run_checks`, `WorkerProcess`, templates |
| S01B | The web shell and the route `#/paths/plugins` slot for the confirmation view |

The frame and runner check groups come from S02C, which runs in the same wave. `install_plugin` calls `run_checks` and so uses every group that exists when it runs. The VALs of this step use plugins whose kinds S02C does not change the result of (ingestor) or that pass in both cases (item type).

## 3. Architecture slice

Components: `CMP_PluginHost`, `CMP_SetupViews` (the confirmation view only). Read first: [plugin-architecture.md §3, §5, §6 and §7.2](../../architecture/plugin-architecture.md), [decision 0016](../../decisions/0016-plugin-isolation.md) with its update of 2026-12-06, [decision 0022](../../decisions/0022-phone-access-over-tailscale.md), the ledger rows `install_plugin` to `get_item_types` and "Worker protocol" in [README §8.1](../README.md#81-interface-ledger).

### 3.1 Modules

| Module | Interface |
|---|---|
| `organon/plugins/index_file.py` | `PluginIndex(home)`: reads and writes `$ORGANON_HOME/plugins/index.json` atomically. Entry: `{"plugin_id", "version", "kind", "contract", "origin": "builtin" or "installed", "state": "confirmed" or "awaiting_confirmation" or "rejected", "server_parts": [paths], "license", "content_sha256", "installed_at", "confirmed_at", "report"}` |
| `organon/plugins/install.py` | `install(source_path: Path) -> IndexEntry`: §3.3 |
| `organon/plugins/builtin.py` | `register_builtins(index, repo_root)`: at server start, adds each `plugins/builtin/<id>/` with `origin = builtin`, `state = confirmed`, `report = null`. No checks at start; the tests of each built-in plugin run its kit checks |
| `organon/plugins/core.py` | `CORE_ITEM_TYPES: tuple[str, ...]`: empty in this step; S02E adds `flashcard`, `choice`, `typed-answer`. `enable_core_types(conn, path_id)` |
| `organon/plugins/needs.py` | `Device` (`StrEnum`): `phone`, `computer`. `DEVICE_CAPABILITIES = {phone: {"microphone", "camera", "keyboard"}, computer: {"microphone", "camera", "keyboard", "wide-screen", "midi"}}`. `can_run(needs: Needs, device: Device, services_available: set[str]) -> bool`: true when every device need is in the capabilities and every service need is available |
| `organon/plugins/services.py` | `available_services() -> set[str]`: empty set in this step; later steps register services |
| `organon/plugins/workers.py` | `WorkerPool`: one `WorkerProcess` per plugin version, started at the first call; `call(plugin_id, version, method, params, timeout_s)`; a time out kills the process, and the next call starts a new one. Memory limit: `resource.setrlimit(RLIMIT_AS, 1 GiB)` in `preexec_fn` on Linux and macOS; on Windows a job object with `JOB_OBJECT_LIMIT_PROCESS_MEMORY` through `ctypes`. Default time limits: `health` 5 s, `grade` and `check` 10 s, `ingest` and `audio_grade` 600 s. A progress message with a larger `done` starts the limit again, up to 12 hours for one call |
| `organon/ops/plugins.py` | The operations of §3.2 |
| `organon/web/static/js/sections/plugins.js` | The confirmation view of §3.4 |

### 3.2 Operations

Shapes are the ledger shapes. Rules:

| Operation | Who | Rules |
|---|---|---|
| `install_plugin` | A | §3.3. Refused through the private network like every write of the agent group (S08A adds the shared guard; this step refuses requests with a `Tailscale-User-Login` header itself) |
| `confirm_plugin` | W | Accepts only when the `Origin` header is `http://127.0.0.1:<port>` or `http://localhost:<port>`, and no `Tailscale-User-Login` or `Tailscale-User-Name` header is present. Else 403 `confirmation_required_from_web`. Only a plugin in `awaiting_confirmation` can change; else 409 `version_conflict`. `reject` sets `rejected` and removes the plugin folder |
| `list_plugins` | A, W | All index entries, newest first; `paths` lists the path ids of the subject in the body that enable it; the body is `{"subject_id"?}` |
| `enable_plugin` | A | 404 `unknown_path` when the path row does not exist; 404 `unknown_plugin` when no version of that major is installed; 409 `plugin_not_confirmed` when the newest version of that major is `awaiting_confirmation`; inserts a `path_plugin` row with `enabled_at`; enabling twice is no error |
| `disable_plugin` | A | Sets `disabled_at` on the open row. Items of the plugin leave the sessions from S07B on; their records stay |
| `get_item_types` | A, W | The item-type plugins enabled for the path and confirmed, each in the ledger shape. `view_url` is `/plugins/<id>/<version>/<frame>` |
| `_test/create_path_row` | test | `{"subject_id", "path_id", "title"}`: inserts a `path` row and calls `enable_core_types`; gives `{"path_id"}` |

New error codes: `plugin_not_confirmed` (409), `confirmation_required_from_web` (403), `unknown_plugin` (404).

### 3.3 Install rules

```mermaid
flowchart TB
    req[install_plugin source_path] --> read[Folder, or zip with safe names only]
    read --> man[Read plugin.json]
    man --> same{Same id and version installed?}
    same -->|same content hash| ret[Return the existing entry]
    same -->|other content| conflict[409 version_conflict]
    same -->|no| copy[Stage a copy]
    copy --> static[Static checks: manifest, files, license, paths]
    static -->|a check failed| reject[Remove the copy; 422 plugin_check_failed, one error per failed check]
    static -->|all pass| parts{Has a worker entry?}
    parts -->|yes| wait[Register: awaiting_confirmation; no plugin code runs]
    parts -->|no| check[run_checks on the copy]
    check -->|a check failed| reject
    check -->|all pass| ok[Register: confirmed]
    wait --> confirm[Learner confirms in the web interface]
    confirm --> late[run_checks on the installed copy, worker checks included]
    late -->|a check failed| removed[State rejected; remove the folder; 422 plugin_check_failed]
    late -->|all pass| done[State confirmed; enable_plugin accepts it]
```

- A zip entry with an absolute name, `..`, or a link is refused with 422 `schema_violation`.
- A worker path that is absolute, or that resolves outside the plugin folder, fails `package.files_exist`.
- `server_parts` = the worker entry and every file in its folder.
- `content_sha256` is the SHA-256 of the sorted list of `<relative path>\0<file sha256>` lines.
- The error list of a failed install uses `field` = the check id and `message` = the message of the check, so it equals the kit report.

### 3.4 Confirmation view

Route `#/paths/plugins`, inside the Path setup section of the shell. `<main data-section="plugins">` holds `<section data-testid="plugin-confirmations">`.

| Element | Content |
|---|---|
| One card per plugin in `awaiting_confirmation` | `data-testid="plugin-card-<id>-<version>"`; title, version, kind, license, the list of server parts, the count of passed checks, and the text "This plugin runs code on this computer. Confirm only a plugin that you asked for." |
| Buttons | "Confirm" `data-testid="confirm-<id>-<version>"` and "Reject" `data-testid="reject-<id>-<version>"`, each at least 44 × 44 CSS pixels; a press calls `confirm_plugin` with `fetch` from the page, so the browser sends the `Origin` header |
| After a press | The card shows the new state in `data-testid="plugin-state-<id>-<version>"` (`confirmed` or `rejected`) |
| Empty list | The text "No plugin waits for a confirmation." in `data-testid="plugin-confirmations-empty"` |

The view uses the tokens and components of the approved design (D0, S01B). It works at 360 CSS pixels.

### 3.5 Tables (migration `0230_path_core.sql`)

| Table | Columns |
|---|---|
| `path` | `id TEXT PRIMARY KEY`, `title TEXT NOT NULL`, `goal TEXT`, `deadline TEXT`, `desired_retention REAL NOT NULL DEFAULT 0.90`, `voice TEXT`, `voice_language TEXT`, `current_version INTEGER` |
| `path_plugin` | `path_id TEXT NOT NULL REFERENCES path(id)`, `plugin_id TEXT NOT NULL`, `major INTEGER NOT NULL`, `enabled_at TEXT NOT NULL`, `disabled_at TEXT` |

S06A adds `path_version` and the other path tables, and uses this `path` table.

### 3.6 Must not change

`organon/kit/` (it only calls `run_checks`), `plugin-kit/contracts/`, `organon/engine/`, `pscpp/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

fastapi 0.165.1, pydantic 2.14.4, Python standard library `zipfile`, `resource`, `ctypes`, `subprocess`.

## 5. Files to create or change

```text
organon/plugins/index_file.py  install.py  builtin.py  core.py  needs.py  services.py  workers.py
organon/ops/plugins.py  organon/ops/testing.py (create_path_row)
organon/store/migrations/0230_path_core.sql
organon/web/static/js/sections/plugins.js  organon/web/static/css/ (only rules that the design system does not have)
tests/unit/plugins/test_install.py  test_needs.py  test_workers.py  test_index_file.py
tests/integration/test_plugin_ops.py  tests/e2e/test_plugin_confirmation.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_install.py::test_failed_check_removes_copy_and_lists_checks` | A bad-license copy gives `plugin_check_failed` with the field `package.license_spdx`, and no folder stays |
| `test_install.py::test_zip_with_parent_path_is_refused` | A zip entry `../x` gives `schema_violation` and writes nothing |
| `test_install.py::test_same_version_other_content_conflicts` | A changed file with the same version gives `version_conflict` |
| `test_install.py::test_worker_plugin_awaits_confirmation` | The ingestor template gets `awaiting_confirmation` and its `server_parts` |
| `test_needs.py::test_wide_screen_runs_on_computer_only` | `{"devices": ["wide-screen"]}` gives true for `computer` and false for `phone` |
| `test_needs.py::test_missing_service_blocks` | `{"services": ["proof-checker"]}` gives false with an empty service set |
| `test_workers.py::test_time_out_restarts_worker` | A 1 s limit on a sleeping method raises, and the next `health` call works |
| `test_workers.py::test_memory_limit_on_linux` | A worker that allocates 2 GiB fails with an error, and the server process lives (skipped on other systems) |
| `test_plugin_ops.py::test_enable_before_confirm_is_409` | `plugin_not_confirmed` |
| `test_plugin_ops.py::test_confirm_without_origin_is_403` | `confirmation_required_from_web` |
| `test_plugin_ops.py::test_confirm_with_tailscale_header_is_403` | Same code with `Origin` set and `Tailscale-User-Login` present |
| `test_plugin_ops.py::test_item_type_enabled_for_one_path_only` | `get_item_types` of path A lists the plugin; path B does not |
| `test_plugin_confirmation.py::test_confirm_button_changes_state` | Playwright: the card shows `confirmed` after a click |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S02D`, `serve.sh start`, then SEED_SUBJECT of [protocol §7.3](../verification-protocol.md#73-seeds) and this seed:

```bash
cat > "$WORK/seed_paths.json" <<'JSON'
{"steps": [
  {"op": "_test/create_path_row", "body": {"subject_id": "${subject}", "path_id": "path-a", "title": "Path A"}},
  {"op": "_test/create_path_row", "body": {"subject_id": "${subject}", "path_id": "path-b", "title": "Path B"}}
]}
JSON
apiseq.py "$WORK/seed_paths.json" --vars "$EVIDENCE/vars.json"
export SUBJECT=$(jq -r .subject "$EVIDENCE/vars.json")
mkdir -p "$WORK/plugins"
organon plugin new --kind item-type --id val-item --dest "$WORK/plugins"
for p in desktop phone360 pixel7 iphone14; do organon plugin new --kind ingestor --id val-ing-$p --dest "$WORK/plugins"; done
cp -r "$WORK/plugins/val-item" "$WORK/plugins/val-bad"
jq '.id = "val-bad" | .license = "NOT-A-LICENSE"' "$WORK/plugins/val-bad/plugin.json" > "$WORK/m.json" && mv "$WORK/m.json" "$WORK/plugins/val-bad/plugin.json"
api() { curl -s -o "$EVIDENCE/last.json" -w '%{http_code}' -X POST -H 'content-type: application/json' "${@:3}" -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
export -f api
```

```gherkin
Scenario: VAL_DEV_S02D_1 Install runs the kit checks and rejects a broken plugin with the same check ids
  # covers: SYS_STUDY_PluginInstall
  Given a copy of the item-type template with a bad license
  When the agent installs it through the API
  Then the status is 422 and the error fields equal the failed check ids of organon plugin check
  And no folder for it stays in ORGANON_HOME
```

```bash
run_val.sh VAL_DEV_S02D_1.1 -- "organon plugin check $WORK/plugins/val-bad --report $EVIDENCE/kit-bad.json > /dev/null; jq -c '[.checks[] | select(.status == \"failed\") | .id] | sort' $EVIDENCE/kit-bad.json > $EVIDENCE/kit-ids.json && test \$(api install_plugin '{\"source_path\": \"$WORK/plugins/val-bad\"}') = 422 && jq -c '[.errors[] | .field] | sort' $EVIDENCE/last.json > $EVIDENCE/api-ids.json && jq -e '.errors[0].code == \"plugin_check_failed\"' $EVIDENCE/last.json && diff $EVIDENCE/kit-ids.json $EVIDENCE/api-ids.json"
run_val.sh VAL_DEV_S02D_1.2 -- "test ! -e $ORGANON_HOME/plugins/val-bad"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S02D_2 A plugin without a server part is enabled for one path only and shows in its catalog
  # covers: SYS_STUDY_PluginInstall, SYS_STUDY_ItemTypeCatalog
  Given the item-type template
  When the agent installs it and enables it for path A
  Then its state is confirmed, the catalog of path A lists it with its schemas and needs, and the catalog of path B does not
```

```bash
run_val.sh VAL_DEV_S02D_2.1 -- "test \$(api install_plugin '{\"source_path\": \"$WORK/plugins/val-item\"}') = 200 && jq -e '.state == \"confirmed\" and .server_parts == []' $EVIDENCE/last.json"
run_val.sh VAL_DEV_S02D_2.2 -- "test \$(api enable_plugin '{\"subject_id\": \"$SUBJECT\", \"path_id\": \"path-a\", \"plugin_id\": \"val-item\", \"major\": 1}') = 200 && jq -e '.enabled | map(.plugin_id) | index(\"val-item\") != null' $EVIDENCE/last.json"
run_val.sh VAL_DEV_S02D_2.3 -- "test \$(api get_item_types '{\"subject_id\": \"$SUBJECT\", \"path_id\": \"path-a\"}') = 200 && jq -e '.item_types[] | select(.type == \"val-item@1\") | (.schemas.body != null and .schemas.answer != null and .schemas.input != null and .needs.devices != null and .needs.services != null and .thresholds.fail_below == 0.5 and .thresholds.pass_at == 1 and (.view_url | startswith(\"/plugins/val-item/1.0.0/\")))' $EVIDENCE/last.json"
run_val.sh VAL_DEV_S02D_2.4 -- "test \$(api get_item_types '{\"subject_id\": \"$SUBJECT\", \"path_id\": \"path-b\"}') = 200 && jq -e '[.item_types[] | select(.type == \"val-item@1\")] | length == 0' $EVIDENCE/last.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S02D_3 A plugin with a server part waits for the confirmation of the learner
  # covers: SYS_STUDY_PluginInstall
  Given four ingestor plugins, each with a worker
  When the agent installs them and tries to enable one
  Then each state is awaiting_confirmation with its server parts, enable gives 409 plugin_not_confirmed,
  And confirm_plugin from curl without the server origin, or with a Tailscale header, gives 403
```

```bash
run_val.sh VAL_DEV_S02D_3.1 -- "for p in desktop phone360 pixel7 iphone14; do test \$(api install_plugin \"{\\\"source_path\\\": \\\"$WORK/plugins/val-ing-\$p\\\"}\") = 200 && jq -e '.state == \"awaiting_confirmation\" and (.server_parts | length >= 1)' $EVIDENCE/last.json || exit 1; done"
run_val.sh VAL_DEV_S02D_3.2 -- "test \$(api enable_plugin '{\"subject_id\": \"$SUBJECT\", \"path_id\": \"path-a\", \"plugin_id\": \"val-ing-desktop\", \"major\": 1}') = 409 && jq -e '.errors[0].code == \"plugin_not_confirmed\"' $EVIDENCE/last.json"
run_val.sh VAL_DEV_S02D_3.3 -- "test \$(api confirm_plugin '{\"plugin_id\": \"val-ing-desktop\", \"version\": \"1.0.0\", \"decision\": \"confirm\"}') = 403 && jq -e '.errors[0].code == \"confirmation_required_from_web\"' $EVIDENCE/last.json"
run_val.sh VAL_DEV_S02D_3.4 -- "test \$(api confirm_plugin '{\"plugin_id\": \"val-ing-desktop\", \"version\": \"1.0.0\", \"decision\": \"confirm\"}' -H \"Origin: http://127.0.0.1:$ORGANON_PORT\" -H 'Tailscale-User-Login: someone@example.org') = 403"
run_val.sh VAL_DEV_S02D_3.5 -- "test \$(api list_plugins '{}') = 200 && jq -e '[.plugins[] | select(.plugin_id | startswith(\"val-ing-\")) | .state] | unique == [\"awaiting_confirmation\"]' $EVIDENCE/last.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S02D_4 The learner confirms a plugin in the web interface on each device profile
  # covers: SYS_STUDY_PluginInstall
  Given one waiting ingestor plugin per profile
  When the learner opens Path setup, Plugins and taps Confirm
  Then the card shows confirmed, the page fits the screen, and enable_plugin now succeeds
```

```bash
for p in desktop phone360 pixel7 iphone14; do
  run_val.sh VAL_DEV_S02D_4.$p -- "browse.py --val VAL_DEV_S02D_4 --profiles $p --do 'goto:/#/paths/plugins' --do 'expect-visible:[data-testid=\"plugin-card-val-ing-$p-1.0.0\"]' --do 'shot:before-$p' --do 'check:fits-width' --do 'check:touch-targets' --do 'check:axe' --do 'tap:[data-testid=\"confirm-val-ing-$p-1.0.0\"]' --do 'expect-text:[data-testid=\"plugin-state-val-ing-$p-1.0.0\"]=confirmed' --do 'check:no-external' --do 'check:console-clean' --do 'shot:after-$p'"
done
run_val.sh VAL_DEV_S02D_4.enable -- "for p in desktop phone360 pixel7 iphone14; do test \$(api enable_plugin \"{\\\"subject_id\\\": \\\"$SUBJECT\\\", \\\"path_id\\\": \\\"path-a\\\", \\\"plugin_id\\\": \\\"val-ing-\$p\\\", \\\"major\\\": 1}\") = 200 || exit 1; done"
```

Pass condition: each command exits 0, and `$EVIDENCE/VAL_DEV_S02D_4/` has the eight screenshots `before-<profile>-<profile>.png` and `after-<profile>-<profile>.png`.

```gherkin
Scenario: VAL_DEV_S02D_5 Device needs decide where an item type can run
  # covers: SYS_STUDY_DeviceNeeds
  Given the needs rule of the plugin host
  When the verifier checks fixed needs against the phone and the computer
  Then each result is the stated boolean, and the catalog keeps the needs of the manifest
```

```bash
run_val.sh VAL_DEV_S02D_5.1 -- python - <<'PY'
from organon.plugins.needs import can_run, Device
cases = [({"devices": [], "services": []}, Device.phone, set(), True),
         ({"devices": ["wide-screen"], "services": []}, Device.phone, set(), False),
         ({"devices": ["wide-screen"], "services": []}, Device.computer, set(), True),
         ({"devices": ["midi"], "services": []}, Device.phone, set(), False),
         ({"devices": ["microphone", "camera"], "services": []}, Device.phone, set(), True),
         ({"devices": [], "services": ["proof-checker"]}, Device.computer, set(), False),
         ({"devices": [], "services": ["proof-checker"]}, Device.computer, {"proof-checker"}, True)]
for needs, dev, svc, want in cases:
    got = can_run(needs, dev, svc)
    assert got == want, (needs, dev, svc, got)
print("ok")
PY
run_val.sh VAL_DEV_S02D_5.2 -- "test \$(api get_item_types '{\"subject_id\": \"$SUBJECT\", \"path_id\": \"path-a\"}') = 200 && jq -e --argjson m \"\$(jq .needs $WORK/plugins/val-item/plugin.json)\" '.item_types[] | select(.type == \"val-item@1\") | .needs == \$m' $EVIDENCE/last.json"
```

Pass condition: each command exits 0. `can_run` accepts the needs as a dict or a `Needs` model.

```gherkin
Scenario: VAL_DEV_S02D_6 The tests pass
  # covers: SYS_STUDY_PluginInstall, SYS_STUDY_ItemTypeCatalog, SYS_STUDY_DeviceNeeds
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S02D_6 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0. After the last VAL: `serve.sh stop`.

## 8. Out of scope

- The core item types (S02E); `CORE_ITEM_TYPES` stays empty here.
- `migrate_items` (comes with the first major version 2 of a plugin; S06B owns items).
- The shared private-network guard for every agent write (S08A).
- Use of `can_run` in sessions (S07B), use of workers by ingest (S03B) and by grades (S07B).
- Paths with versions, units and goals (S06A).
