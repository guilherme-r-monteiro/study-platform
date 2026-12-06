# S08A: Private network access: documentation and write guard

Wave 2. Model class: low-budget implementer (one request check and one README part). Size: S. Slice: 8.

## 1. Goal

Document how the learner opens Organon on the phone through the private network (Tailscale), and stop each write of the agent group that comes through it.
After this step the phone can study through `tailscale serve`, and only the computer can change the corpus, the paths and the plugins ([decision 0022](../../decisions/0022-phone-access-over-tailscale.md)).

- System requirements delivered: `SYS_STUDY_PrivateNetworkAccess`.
- Acceptance scenarios moved forward: `VAL_STUDY_PhoneSession`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S01A | The operation registry with the `who` and `writes` flags of each operation, and the route dispatcher |

## 3. Architecture slice

Component: `CMP_Launcher`. Read first: [deployment-and-access.md §3](../../architecture/deployment-and-access.md#3-network-access), [decision 0022](../../decisions/0022-phone-access-over-tailscale.md).

### 3.1 The guard

`organon/api/network_guard.py`:

| Function | Rule |
|---|---|
| `TAILSCALE_HEADERS = ("tailscale-user-login", "tailscale-user-name")` | The identity headers that `tailscale serve` adds |
| `came_through_private_network(headers) -> bool` | True when one of the headers is present (names compare without case) |
| `is_agent_write(spec: OperationSpec) -> bool` | True when `"agent" in spec.who and spec.writes` |

`organon/api/app.py` calls the guard in the dispatcher of each `POST /api/v1/<name>` route, before input validation:
when `is_agent_write(spec)` and `came_through_private_network(request.headers)`, the response is status 403 with `{"errors": [{"field": null, "code": "private_network_write", "message": "Agent write operations are allowed only from the computer."}]}`.
Read operations and web operations (`who` without `agent`) pass. `confirm_plugin` of S02D does its own stricter check.
The guard works for each operation that a later step registers, with no change to that step.

`ErrorCode.PRIVATE_NETWORK_WRITE = "private_network_write"` goes into `organon/errors.py`.

### 3.2 Documentation

`README.md` gets a part "Use on the phone" with:

1. Install Tailscale on the computer and on the phone, with the same account.
2. Start: `tailscale serve --bg 8770` (the port of `organon serve` before the switch of S17A).
3. Open the address that `tailscale serve status` shows, on the phone.
4. Stop: `tailscale serve --https=443 off`.
5. A warning: do not open the port on the local network or the internet, and do not bind the server to another address. Organon has no password.
6. A note: requests through Tailscale can study, but cannot change the corpus, the paths or the plugins.

### 3.3 Must not change

The bind address of S01A (always `127.0.0.1`), the operations themselves, `pscpp/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

No new package. fastapi 0.165.1 (installed). Tests use pytest 9.2.0 and httpx 0.29.0.

## 5. Files to create or change

```text
organon/api/network_guard.py
organon/api/app.py           one call of the guard in the dispatcher
organon/errors.py            the new error code
README.md                    the part "Use on the phone"
tests/unit/api/test_network_guard.py
tests/integration/test_private_network_guard.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_network_guard.py::test_header_names_ignore_case` | `Tailscale-User-Login` and `tailscale-user-login` both count |
| `test_network_guard.py::test_agent_write_flag` | `who={"agent"}, writes=True` is an agent write; `who={"web"}, writes=True` is not; `who={"agent"}, writes=False` is not |
| `test_private_network_guard.py::test_create_subject_through_tailscale_is_refused` | Status 403, code `private_network_write`, and no new subject in `registry.json` |
| `test_private_network_guard.py::test_create_subject_from_computer_passes` | Without the headers, status 200 |
| `test_private_network_guard.py::test_read_through_tailscale_passes` | `list_subjects` with the headers gives 200 |
| `test_private_network_guard.py::test_guard_applies_to_new_operations` | A dummy agent write operation registered in the test is refused with the headers |
| `test_private_network_guard.py::test_readme_documents_commands` | `README.md` has `tailscale serve --bg 8770` and `tailscale serve --https=443 off` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S08A`, then `serve.sh start`.

```gherkin
Scenario: VAL_DEV_S08A_1 The README documents the private network commands and the warning
  # covers: SYS_STUDY_PrivateNetworkAccess
  Given the clean clone
  When the verifier reads README.md
  Then it has the start command, the stop command and the warning about the local network
```

```bash
run_val.sh VAL_DEV_S08A_1 -- "grep -q 'tailscale serve --bg 8770' README.md && grep -q 'tailscale serve --https=443 off' README.md && grep -qi 'local network' README.md && grep -qi 'no password' README.md"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S08A_2 An agent write through the private network is refused
  # covers: SYS_STUDY_PrivateNetworkAccess
  Given the server runs
  When a request with the Tailscale identity headers calls create_subject
  Then the status is 403 with the code private_network_write and no subject is created
```

```bash
run_val.sh VAL_DEV_S08A_2 -- "test \$(curl -s -o $EVIDENCE/ts.json -w '%{http_code}' -X POST -H 'content-type: application/json' -H 'Tailscale-User-Login: learner@example.org' -H 'Tailscale-User-Name: Learner' -d '{\"title\": \"Blocked\", \"language\": \"es\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/create_subject) = 403 && jq -e '.errors[0].code == \"private_network_write\"' $EVIDENCE/ts.json && curl -sf -X POST -H 'content-type: application/json' -d '{}' http://127.0.0.1:$ORGANON_PORT/api/v1/list_subjects | jq -e '[.subjects[].title] | index(\"Blocked\") == null'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S08A_3 Reads through the private network and writes from the computer pass
  # covers: SYS_STUDY_PrivateNetworkAccess
  Given the server runs
  When a request with the headers reads the subjects, and a request without the headers creates a subject
  Then both succeed
```

```bash
run_val.sh VAL_DEV_S08A_3.1 -- "curl -sf -X POST -H 'content-type: application/json' -H 'Tailscale-User-Login: learner@example.org' -d '{}' http://127.0.0.1:$ORGANON_PORT/api/v1/list_subjects | jq -e '.subjects | type == \"array\"'"
run_val.sh VAL_DEV_S08A_3.2 -- "curl -sf -X POST -H 'content-type: application/json' -d '{\"title\": \"Spanish\", \"language\": \"es\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/create_subject | jq -e '.subject_id | length > 0'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S08A_4 Every agent write operation in the OpenAPI description is guarded
  # covers: SYS_STUDY_PrivateNetworkAccess
  Given the server runs with all operations of the current commit
  When the verifier sends an empty body with the headers to each agent write operation
  Then each answer is 403 with private_network_write
```

```bash
run_val.sh VAL_DEV_S08A_4 -- "python -c 'import organon.ops; from organon.api.registry import OPERATIONS; print(\"\\n\".join(n for n, s in OPERATIONS.items() if \"agent\" in s.who and s.writes))' > $EVIDENCE/agent_writes.txt && test -s $EVIDENCE/agent_writes.txt && while read op; do c=\$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'content-type: application/json' -H 'Tailscale-User-Login: x' -d '{}' http://127.0.0.1:$ORGANON_PORT/api/v1/\$op); test \"\$c\" = 403 || { echo \"\$op \$c\"; exit 1; }; done < $EVIDENCE/agent_writes.txt"
```

Pass condition: exit 0. In the regression set of later steps this VAL checks each agent write operation that exists then.

```gherkin
Scenario: VAL_DEV_S08A_5 The tests of the step pass
  # covers: SYS_STUDY_PrivateNetworkAccess
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S08A_5 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Running `tailscale serve` in a VAL: the verifier host has no Tailscale network. The VALs send the headers that `tailscale serve` adds.
- The phone session itself (S07D, S08C).
- The port change at the switch: S17A changes the README command to `tailscale serve --bg 8765`.
