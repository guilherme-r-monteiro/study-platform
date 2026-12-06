# Requirements

The design follows one chain. Each level traces to the level above it.

```mermaid
flowchart TB
    stk[Stakeholder requirements: REQ_STUDY_*] --> val[Acceptance scenarios: VAL_STUDY_*]
    stk --> sys[System requirements: SYS_STUDY_*]
    sys --> arch[Architecture components: CMP_*]
    sys --> adr[Decision records]
    sys --> slices[Implementation slices]
```

| Level | Document | Id format | Traces to |
|---|---|---|---|
| Stakeholders and their needs | [stakeholder-requirements.md](stakeholder-requirements.md) | `REQ_STUDY_<Summary>` | the user's intent |
| Acceptance criteria | [stakeholder-requirements.md](stakeholder-requirements.md) §3 | `VAL_STUDY_<TestCase>` | one or more `REQ_STUDY_*` |
| System requirements | [system-requirements.md](system-requirements.md) | `SYS_STUDY_<Summary>` | one or more `REQ_STUDY_*` |
| Components | [../architecture/components-and-allocation.md](../architecture/components-and-allocation.md) | `CMP_<Name>` | the `SYS_STUDY_*` allocated to it |
| Decisions | [../decisions/](../decisions/README.md) | `NNNN` | the `SYS_STUDY_*` each decision satisfies |
| Build steps | [../architecture/implementation-slices.md](../architecture/implementation-slices.md) | slice number | the `SYS_STUDY_*` each slice delivers |

How the learner uses the platform, alone and with an agent, is in the [concept of operations](../concept/concept-of-operations.md): modes, sections, journeys and the gaps against the system requirements.

Rules:

1. Every system requirement traces to at least one stakeholder requirement.
2. Every system requirement is allocated to at least one component.
3. Every component has at least one system requirement. A component without a requirement is removed.
4. Every system requirement is delivered by at least one implementation slice.
5. Every stakeholder requirement has at least one acceptance scenario.

## Inputs that can add requirements later

| Input | State | Effect |
|---|---|---|
| Research report on the state of the art in learning (spaced repetition, retrieval practice, interleaving and related methods), 2026-12-06 | Received; used in [system-requirements.md](system-requirements.md) | The system requirements marked "(research)" come from it. The methods and their evidence are in [../learning-methods.md](../learning-methods.md). |
| [../learning-methods.md](../learning-methods.md) (contributor guidance) | Next review on the date in the document | A review can change system requirements. A new requirement enters this chain at the correct level and gets its trace, allocation and slice. |
| Study of the corpus processing and retrieval technique, 2026-12-06 | Received; used in the architecture | Selected the technique in [../architecture/corpus-pipeline.md](../architecture/corpus-pipeline.md) and [decision 0014](../decisions/0014-structure-first-hybrid-retrieval.md). |
| Answers to the decisions for the learner in [../architecture/implementation-slices.md](../architecture/implementation-slices.md#decisions-for-the-learner) | Open | Can change parameters or add system requirements |
| Decision of the learner on the plugin kit, 2026-12-06 | Accepted | Added `SYS_STUDY_PluginKit` and `SYS_STUDY_PluginInstall`, marked "(plugin kit)" |
