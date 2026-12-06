# 0004. Evolve in place; migrate PSCPP through views

Status: proposed. Date: 2026-12-06.

Satisfies: no system requirement. This decision answers the constraint that the existing installation and its data keep working during the change. The steps are in [migration.md](../architecture/migration.md).

Updated 2026-12-06: the existing database becomes one subject ([0013](0013-one-database-per-subject.md)).

Updated 2026-12-06: the existing subject keeps its current agenda (topic cycles of `pscpp/agenda.py`) until the learner asks to move it to the FSRS unit recall. The move is an explicit action of the learner in the web interface. It seeds the FSRS states of the units from the cycle history at that time. The switch to the new interface does not move it.

## Context

The learner uses the PSCPP platform every day until the exam in November 2027. The code is Portuguese, with tables such as `questao`, `resposta`, `giro_evento`, `biblio_secao`. A rewrite would stop that use or create two systems to keep in step.

## Decision

- The new package (`organon/`) grows next to `pscpp/` in the same repository.
- Phase A: generic read views over the legacy tables. The new engine reads PSCPP through the views. Writes stay in `pscpp/`.
- Phase B: new features use new tables only.
- Phase C: per group of tables, copy into generic tables, keep `legacy_<name>` copies, and add compatibility views with the old names and `INSTEAD OF` triggers, so the legacy code keeps working. In the same transaction, legacy views that read the group (for example `atividade`) are dropped before the rename and created again over the compatibility views.
- Every migration runs after an online backup with an integrity check, and writes an audit of row counts.

## Alternatives

- **Big-bang rewrite with a one-time data conversion.** High risk during exam preparation; one failure blocks study.
- **Keep PSCPP forever on legacy tables, generic engine only for new learning paths.** Two code paths for the same features, forever.
- **Copy PSCPP data once into a new database and freeze the old one.** The learner loses current behavior until every screen is ported.

## Consequences

- Each step is shippable and reversible.
- For some time, two sets of names exist. Contract tests keep them equal.
- Phase C can wait until after the exam without blocking new learning paths.
