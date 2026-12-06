import json
import re
import sys
from pathlib import Path

from pydantic import BaseModel

SYSTEM_REQUIREMENTS_FILE = Path("docs/requirements/system-requirements.md")
COMPONENTS_FILE = Path("docs/architecture/components-and-allocation.md")
SLICES_FILE = Path("docs/architecture/implementation-slices.md")
STEPS_FOLDER = Path("docs/roadmap/steps")
ROADMAP_FILE = Path("docs/roadmap/README.md")

SYSTEM_REQUIREMENT_PATTERN = re.compile(r"SYS_STUDY_[A-Za-z]+")
COMPONENT_PATTERN = re.compile(r"CMP_[A-Za-z]+")
VAL_PATTERN = re.compile(r"VAL_DEV_[A-Z0-9]+_[0-9]+")
STEP_ID_PATTERN = re.compile(r"\[([A-Z][A-Z0-9]*)\]")
PARENTHESES_PATTERN = re.compile(r"\([^)]*\)")
SCENARIO_PREFIX = "Scenario:"
COVERS_PREFIX = "# covers:"
SLICE_REQUIREMENTS_HEADER = "System requirements"
COMPONENTS_SECTION = "## 2."
ALLOCATION_SECTION = "## 3."
STEPS_SECTION = "## 5."
SECTION_PREFIX = "## "
BACKTICK = "`"
CELL_SEPARATOR = "|"

Cells = list[str]


class TraceReport(BaseModel):
    requirement_without_component: list[str] = []
    component_without_requirement: list[str] = []
    unknown_component_in_allocation: list[str] = []
    requirement_without_slice: list[str] = []
    requirement_without_step_val: list[str] = []
    duplicate_val_ids: list[str] = []
    step_file_not_in_table: list[str] = []
    table_step_without_file: list[str] = []
    requirements: int = 0
    components: int = 0
    steps: int = 0
    vals: int = 0

    def problems(self) -> dict[str, list[str]]:
        return {
            name: value
            for name, value in self.model_dump().items()
            if isinstance(value, list) and value
        }


def split_cells(line: str) -> Cells:
    cells: Cells = []
    current: list[str] = []
    inside_backticks = False
    for character in line.strip():
        if character == BACKTICK:
            inside_backticks = not inside_backticks
        if character == CELL_SEPARATOR and not inside_backticks:
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(character)
    cells.append("".join(current).strip())
    return cells[1:-1] if line.strip().endswith(CELL_SEPARATOR) else cells[1:]


def table_rows(text: str) -> list[Cells]:
    return [split_cells(line) for line in text.splitlines() if line.startswith(CELL_SEPARATOR)]


def section(text: str, heading_prefix: str) -> str:
    collected: list[str] = []
    inside = False
    for line in text.splitlines():
        if line.startswith(SECTION_PREFIX):
            inside = line.startswith(heading_prefix)
        elif inside:
            collected.append(line)
    return "\n".join(collected)


def ids_in(cell: str, pattern: re.Pattern[str]) -> list[str]:
    return pattern.findall(cell)


def first_id_rows(text: str, pattern: re.Pattern[str]) -> list[Cells]:
    return [row for row in table_rows(text) if row and ids_in(row[0], pattern)[:1] and row[0].startswith(BACKTICK)]


def system_requirement_ids(path: Path) -> list[str]:
    rows = first_id_rows(path.read_text(encoding="utf-8"), SYSTEM_REQUIREMENT_PATTERN)
    return [ids_in(row[0], SYSTEM_REQUIREMENT_PATTERN)[0] for row in rows]


def component_rows(path: Path) -> list[Cells]:
    text = section(path.read_text(encoding="utf-8"), COMPONENTS_SECTION)
    return first_id_rows(text, COMPONENT_PATTERN)


def component_ids(path: Path) -> list[str]:
    return [ids_in(row[0], COMPONENT_PATTERN)[0] for row in component_rows(path)]


def component_requirements(path: Path) -> dict[str, set[str]]:
    return {
        ids_in(row[0], COMPONENT_PATTERN)[0]: set(ids_in(row[-1], SYSTEM_REQUIREMENT_PATTERN))
        for row in component_rows(path)
    }


def allocation(path: Path) -> dict[str, set[str]]:
    text = section(path.read_text(encoding="utf-8"), ALLOCATION_SECTION)
    return {
        ids_in(row[0], SYSTEM_REQUIREMENT_PATTERN)[0]: set(ids_in(row[-1], COMPONENT_PATTERN))
        for row in first_id_rows(text, SYSTEM_REQUIREMENT_PATTERN)
    }


def slice_requirements(path: Path) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    column = -1
    for row in table_rows(path.read_text(encoding="utf-8")):
        if SLICE_REQUIREMENTS_HEADER in row:
            column = row.index(SLICE_REQUIREMENTS_HEADER)
        elif column >= 0 and len(row) > column and row[0].isdigit():
            result[row[0]] = set(ids_in(row[column], SYSTEM_REQUIREMENT_PATTERN))
    return result


def step_id_of(file: Path) -> str:
    return file.stem.split("-")[0]


def scenario_ids_of(text: str) -> list[str]:
    return [
        ids_in(line, VAL_PATTERN)[0]
        for line in text.splitlines()
        if line.strip().startswith(SCENARIO_PREFIX) and ids_in(line, VAL_PATTERN)
    ]


def covers_of(text: str) -> dict[str, set[str]]:
    covers: dict[str, set[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(SCENARIO_PREFIX) and ids_in(stripped, VAL_PATTERN):
            current = ids_in(stripped, VAL_PATTERN)[0]
            covers.setdefault(current, set())
        elif stripped.startswith(COVERS_PREFIX) and current is not None:
            listed = PARENTHESES_PATTERN.sub("", stripped[len(COVERS_PREFIX):])
            covers[current] |= set(ids_in(listed, SYSTEM_REQUIREMENT_PATTERN))
    return covers


def step_files(folder: Path) -> list[Path]:
    return sorted(folder.glob("*.md"))


def step_covers(folder: Path) -> dict[str, dict[str, set[str]]]:
    return {step_id_of(file): covers_of(file.read_text(encoding="utf-8")) for file in step_files(folder)}


def all_scenario_ids(folder: Path) -> list[str]:
    return [
        scenario
        for file in step_files(folder)
        for scenario in scenario_ids_of(file.read_text(encoding="utf-8"))
    ]


def roadmap_table_steps(path: Path) -> set[str]:
    text = section(path.read_text(encoding="utf-8"), STEPS_SECTION)
    return {
        match.group(1)
        for row in table_rows(text)
        if row and (match := STEP_ID_PATTERN.match(row[0]))
    }


def duplicates(items: list[str]) -> list[str]:
    return sorted({item for item in items if items.count(item) > 1})


def check(root: Path) -> TraceReport:
    requirements = system_requirement_ids(root / SYSTEM_REQUIREMENTS_FILE)
    components = component_ids(root / COMPONENTS_FILE)
    allocated = allocation(root / COMPONENTS_FILE)
    needs = component_requirements(root / COMPONENTS_FILE)
    sliced = set().union(*slice_requirements(root / SLICES_FILE).values())
    covers = step_covers(root / STEPS_FOLDER)
    covered = set().union(*(ids for step in covers.values() for ids in step.values()))
    scenarios = all_scenario_ids(root / STEPS_FOLDER)
    table_steps = roadmap_table_steps(root / ROADMAP_FILE)
    file_steps = set(covers)
    return TraceReport(
        requirement_without_component=[r for r in requirements if not allocated.get(r)],
        component_without_requirement=[c for c in components if not needs.get(c)],
        unknown_component_in_allocation=sorted(
            {c for names in allocated.values() for c in names} - set(components)
        ),
        requirement_without_slice=[r for r in requirements if r not in sliced],
        requirement_without_step_val=[r for r in requirements if r not in covered],
        duplicate_val_ids=duplicates(scenarios),
        step_file_not_in_table=sorted(file_steps - table_steps),
        table_step_without_file=sorted(table_steps - file_steps),
        requirements=len(requirements),
        components=len(components),
        steps=len(table_steps),
        vals=len(set(scenarios)),
    )


def main(arguments: list[str]) -> int:
    root = Path(arguments[arguments.index("--root") + 1]) if "--root" in arguments else Path.cwd()
    report = check(root)
    print(json.dumps(report.model_dump(), indent=2))
    return 1 if report.problems() else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
