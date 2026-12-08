import re
from dataclasses import dataclass, field

LED_FORWARD_VOLTS = {"red": 1.8, "green": 2.1, "blue": 3.0, "white": 3.0}
LED_SERIES_OHMS = 10.0
LED_OFF_OHMS = 1000000000.0
LED_LIT_AMPERES = 0.001
CLOSED_SWITCH_OHMS = 0.001
MAX_LED_STEPS = 20
PIVOT_MINIMUM = 1e-12
STATE_EPSILON = 1e-9
OHM_PREFIXES = {"": 1.0, "k": 1000.0, "M": 1000000.0}
VOLT_PATTERN = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*V\s*$")
OHM_PATTERN = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*(k|M)?\s*ohm\s*$")


class ShortCircuit(Exception):
    pass


@dataclass(frozen=True)
class Branch:
    part_id: str
    kind: str
    a: int
    b: int
    value: float


@dataclass(frozen=True)
class Network:
    branches: list[Branch]
    net_count: int


@dataclass
class Solution:
    volts: list[float]
    source_amperes: dict[str, float] = field(default_factory=dict)


def parse_volts(text: str) -> float:
    match = VOLT_PATTERN.match(text)
    if match is None:
        raise ValueError(f"battery value {text!r} is not like '9 V'")
    return float(match.group(1))


def parse_ohms(text: str) -> float:
    match = OHM_PATTERN.match(text)
    if match is None:
        raise ValueError(f"resistor value {text!r} is not like '470 ohm' or '1 kohm'")
    ohms = float(match.group(1)) * OHM_PREFIXES[match.group(2) or ""]
    if ohms <= 0:
        raise ValueError(f"resistor value {text!r} is not above 0 ohm")
    return ohms


def part_value(part: dict) -> float:
    kind, text = part["type"], part["value"]
    if kind == "battery":
        return parse_volts(text)
    if kind == "resistor":
        return parse_ohms(text)
    if kind == "led":
        if text not in LED_FORWARD_VOLTS:
            raise ValueError(f"LED color {text!r} is not one of {sorted(LED_FORWARD_VOLTS)}")
        return LED_FORWARD_VOLTS[text]
    if text not in ("open", "closed"):
        raise ValueError(f"switch value {text!r} is not open or closed")
    return CLOSED_SWITCH_OHMS if text == "closed" else 0.0


def _find(parents: dict[str, str], pin: str) -> str:
    root = pin
    while parents[root] != root:
        root = parents[root]
    return root


def _net_indexes(parts: list[dict], wires: list[dict]) -> dict[str, int]:
    pins = [pin for part in parts for pin in part["pins"]]
    parents = {pin: pin for pin in pins}
    for wire in wires:
        if wire["from"] in parents and wire["to"] in parents:
            parents[_find(parents, wire["from"])] = _find(parents, wire["to"])
    roots: dict[str, int] = {}
    for pin in pins:
        roots.setdefault(_find(parents, pin), len(roots))
    return {pin: roots[_find(parents, pin)] for pin in pins}


def build_network(state: dict) -> Network:
    parts, wires = state["parts"], state["wires"]
    nets = _net_indexes(parts, wires)
    branches = [
        Branch(part["id"], part["type"], nets[part["pins"][0]], nets[part["pins"][1]], part_value(part))
        for part in parts
    ]
    return Network(branches, len(set(nets.values())))


def _conducts(branch: Branch) -> bool:
    return branch.kind != "switch" or branch.value > 0


def _grounds(network: Network) -> list[int]:
    links: list[list[int]] = [[] for _ in range(network.net_count)]
    for branch in network.branches:
        if _conducts(branch):
            links[branch.a].append(branch.b)
            links[branch.b].append(branch.a)
    ground = [-1] * network.net_count
    for start in range(network.net_count):
        if ground[start] >= 0:
            continue
        stack = [start]
        ground[start] = start
        while stack:
            for neighbour in links[stack.pop()]:
                if ground[neighbour] < 0:
                    ground[neighbour] = start
                    stack.append(neighbour)
    return ground


def _stamp_conductance(matrix: list[list[float]], unknown: list[int], a: int, b: int, conductance: float) -> None:
    ia, ib = unknown[a], unknown[b]
    if ia >= 0:
        matrix[ia][ia] += conductance
    if ib >= 0:
        matrix[ib][ib] += conductance
    if ia >= 0 and ib >= 0:
        matrix[ia][ib] -= conductance
        matrix[ib][ia] -= conductance


def _stamp_current(rhs: list[float], unknown: list[int], a: int, b: int, amperes: float) -> None:
    if unknown[a] >= 0:
        rhs[unknown[a]] += amperes
    if unknown[b] >= 0:
        rhs[unknown[b]] -= amperes


def _stamp_source(matrix: list[list[float]], rhs: list[float], unknown: list[int], row: int, branch: Branch) -> None:
    ia, ib = unknown[branch.a], unknown[branch.b]
    if ia >= 0:
        matrix[ia][row] += 1.0
        matrix[row][ia] += 1.0
    if ib >= 0:
        matrix[ib][row] -= 1.0
        matrix[row][ib] -= 1.0
    rhs[row] = branch.value


def _eliminate(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    size = len(rhs)
    for column in range(size):
        pivot = column
        for row in range(column + 1, size):
            if abs(matrix[row][column]) > abs(matrix[pivot][column]):
                pivot = row
        if abs(matrix[pivot][column]) < PIVOT_MINIMUM:
            raise ShortCircuit("the circuit has a short circuit or a loop of batteries")
        matrix[column], matrix[pivot] = matrix[pivot], matrix[column]
        rhs[column], rhs[pivot] = rhs[pivot], rhs[column]
        for row in range(column + 1, size):
            factor = matrix[row][column] / matrix[column][column]
            if factor != 0.0:
                for k in range(column, size):
                    matrix[row][k] -= factor * matrix[column][k]
                rhs[row] -= factor * rhs[column]
    solution = [0.0] * size
    for row in range(size - 1, -1, -1):
        total = rhs[row]
        for k in range(row + 1, size):
            total -= matrix[row][k] * solution[k]
        solution[row] = total / matrix[row][row]
    return solution


def _solve_once(network: Network, lit: set[str]) -> Solution:
    ground = _grounds(network)
    unknown = [-1] * network.net_count
    count = 0
    for net in range(network.net_count):
        if ground[net] != net:
            unknown[net] = count
            count += 1
    sources = [branch for branch in network.branches if branch.kind == "battery"]
    size = count + len(sources)
    matrix = [[0.0] * size for _ in range(size)]
    rhs = [0.0] * size
    for branch in network.branches:
        if branch.kind == "resistor":
            _stamp_conductance(matrix, unknown, branch.a, branch.b, 1.0 / branch.value)
        elif branch.kind == "switch" and branch.value > 0:
            _stamp_conductance(matrix, unknown, branch.a, branch.b, 1.0 / branch.value)
        elif branch.kind == "led" and branch.part_id in lit:
            _stamp_conductance(matrix, unknown, branch.a, branch.b, 1.0 / LED_SERIES_OHMS)
            _stamp_current(rhs, unknown, branch.a, branch.b, branch.value / LED_SERIES_OHMS)
        elif branch.kind == "led":
            _stamp_conductance(matrix, unknown, branch.a, branch.b, 1.0 / LED_OFF_OHMS)
    for offset, branch in enumerate(sources):
        _stamp_source(matrix, rhs, unknown, count + offset, branch)
    values = _eliminate(matrix, rhs)
    volts = [values[unknown[net]] if unknown[net] >= 0 else 0.0 for net in range(network.net_count)]
    return Solution(volts, {branch.part_id: values[count + offset] for offset, branch in enumerate(sources)})


def _branch_amperes(branch: Branch, solution: Solution, lit: set[str]) -> float:
    drop = solution.volts[branch.a] - solution.volts[branch.b]
    if branch.kind == "battery":
        return solution.source_amperes[branch.part_id]
    if branch.kind == "resistor":
        return drop / branch.value
    if branch.kind == "switch":
        return drop / branch.value if branch.value > 0 else 0.0
    return (drop - branch.value) / LED_SERIES_OHMS if branch.part_id in lit else 0.0


def _next_lit(network: Network, solution: Solution, lit: set[str]) -> set[str]:
    following: set[str] = set()
    for branch in network.branches:
        if branch.kind != "led":
            continue
        drop = solution.volts[branch.a] - solution.volts[branch.b]
        if branch.part_id in lit:
            keep = _branch_amperes(branch, solution, lit) >= -STATE_EPSILON
        else:
            keep = drop > branch.value + STATE_EPSILON
        if keep:
            following.add(branch.part_id)
    return following


def solve(state: dict) -> dict[str, dict[str, float]]:
    network = build_network(state)
    lit: set[str] = set()
    solution = _solve_once(network, lit)
    for _ in range(MAX_LED_STEPS):
        following = _next_lit(network, solution, lit)
        if following == lit:
            break
        lit = following
        solution = _solve_once(network, lit)
    return {
        branch.part_id: {
            "volts": solution.volts[branch.a] - solution.volts[branch.b] + 0.0,
            "amperes": _branch_amperes(branch, solution, lit) + 0.0,
        }
        for branch in network.branches
    }
