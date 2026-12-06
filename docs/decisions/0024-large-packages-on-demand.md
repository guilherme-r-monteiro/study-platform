# 0024. Large optional packages install only when a subject needs them

Status: accepted. Date: 2026-12-06.

Satisfies: `SYS_STUDY_InstallFromRepo`, `SYS_STUDY_FormulaExtraction`, `SYS_STUDY_UnitFigures`, `SYS_STUDY_SubjectParameters`.

## Context

Docling (formulas and figures in PDF sources) and the optimizer of the FSRS library (fit of the parameters of a subject) need PyTorch.
PyTorch is a large download. Many subjects need neither: a language course without formulas, or a subject with fewer reviews than the minimum for a fit.
The learner decided on 2026-12-06 ("yes for three"): install them only when a subject needs them.

## Decision

- `pyproject.toml` declares two optional extras: `docling` (Docling 2.156.0 and its PyTorch) and `optimizer` (`fsrs[optimizer]` 6.3.4 and its PyTorch). The default install (`pip install -e .`) has neither.
- The `pdf-docling` ingestor checks at start that Docling imports. If it does not, the ingest job fails with the typed error `extra_not_installed`, which names the extra and the install command `pip install -e ".[docling]"`. The ingestion report shows the same error.
- The default PDF ingestor is `pdf`. The extraction test of step S15A chooses between `pdf` and `pdf-docling` only on a computer where the `docling` extra is installed.
- The parameter fit job checks at start that the optimizer imports. If it does not, the subject keeps the default parameters, and the job stores the reason `optimizer_not_installed` with the review count. The Plan section shows the reason and the install command when the review count is at or above the minimum.
- `organon setup` downloads the model files of an extra only when that extra is installed.

## Alternatives

- **Install both by default.** One step for the learner, but a download of more than 1 GB for each install, also when no subject needs it.
- **Remove both.** Smaller, but no formulas from scanned documents and no fitted parameters.

## Consequences

- The default install stays small and fast.
- An agent that adds a source with formulas reads the typed error and tells the learner the command.
- A subject without the optimizer keeps working with the default FSRS parameters.
