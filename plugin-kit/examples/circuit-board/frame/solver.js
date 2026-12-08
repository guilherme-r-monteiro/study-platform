export const LED_FORWARD_VOLTS = { red: 1.8, green: 2.1, blue: 3.0, white: 3.0 };
export const LED_LIT_AMPERES = 0.001;
const LED_SERIES_OHMS = 10.0;
const LED_OFF_OHMS = 1000000000.0;
const CLOSED_SWITCH_OHMS = 0.001;
const MAX_LED_STEPS = 20;
const PIVOT_MINIMUM = 1e-12;
const STATE_EPSILON = 1e-9;
const OHM_PREFIXES = { "": 1.0, k: 1000.0, M: 1000000.0 };
const VOLT_PATTERN = /^\s*([0-9]+(?:\.[0-9]+)?)\s*V\s*$/;
const OHM_PATTERN = /^\s*([0-9]+(?:\.[0-9]+)?)\s*(k|M)?\s*ohm\s*$/;

export class ShortCircuit extends Error {
  constructor(message) {
    super(message);
    this.name = "ShortCircuit";
    this.code = "short_circuit";
  }
}

export function parseVolts(text) {
  const match = VOLT_PATTERN.exec(text);
  if (match === null) {
    throw new RangeError(`battery value '${text}' is not like '9 V'`);
  }
  return Number(match[1]);
}

export function parseOhms(text) {
  const match = OHM_PATTERN.exec(text);
  if (match === null) {
    throw new RangeError(`resistor value '${text}' is not like '470 ohm' or '1 kohm'`);
  }
  const ohms = Number(match[1]) * OHM_PREFIXES[match[2] ?? ""];
  if (ohms <= 0) {
    throw new RangeError(`resistor value '${text}' is not above 0 ohm`);
  }
  return ohms;
}

export function partValue(part) {
  if (part.type === "battery") {
    return parseVolts(part.value);
  }
  if (part.type === "resistor") {
    return parseOhms(part.value);
  }
  if (part.type === "led") {
    if (!Object.hasOwn(LED_FORWARD_VOLTS, part.value)) {
      throw new RangeError(`LED color '${part.value}' is not one of blue, green, red, white`);
    }
    return LED_FORWARD_VOLTS[part.value];
  }
  if (part.value !== "open" && part.value !== "closed") {
    throw new RangeError(`switch value '${part.value}' is not open or closed`);
  }
  return part.value === "closed" ? CLOSED_SWITCH_OHMS : 0.0;
}

function find(parents, pin) {
  let root = pin;
  while (parents.get(root) !== root) {
    root = parents.get(root);
  }
  return root;
}

function netIndexes(parts, wires) {
  const pins = parts.flatMap((part) => part.pins);
  const parents = new Map(pins.map((pin) => [pin, pin]));
  wires.forEach((wire) => {
    if (parents.has(wire.from) && parents.has(wire.to)) {
      parents.set(find(parents, wire.from), find(parents, wire.to));
    }
  });
  const roots = new Map();
  pins.forEach((pin) => {
    const root = find(parents, pin);
    if (!roots.has(root)) {
      roots.set(root, roots.size);
    }
  });
  return new Map(pins.map((pin) => [pin, roots.get(find(parents, pin))]));
}

function buildNetwork(state) {
  const nets = netIndexes(state.parts, state.wires);
  const branches = state.parts.map((part) => ({
    partId: part.id,
    kind: part.type,
    a: nets.get(part.pins[0]),
    b: nets.get(part.pins[1]),
    value: partValue(part),
  }));
  return { branches, netCount: new Set(nets.values()).size };
}

function conducts(branch) {
  return branch.kind !== "switch" || branch.value > 0;
}

function grounds(network) {
  const links = Array.from({ length: network.netCount }, () => []);
  network.branches.forEach((branch) => {
    if (conducts(branch)) {
      links[branch.a].push(branch.b);
      links[branch.b].push(branch.a);
    }
  });
  const ground = new Array(network.netCount).fill(-1);
  for (let start = 0; start < network.netCount; start += 1) {
    if (ground[start] >= 0) {
      continue;
    }
    const stack = [start];
    ground[start] = start;
    while (stack.length > 0) {
      links[stack.pop()].forEach((neighbour) => {
        if (ground[neighbour] < 0) {
          ground[neighbour] = start;
          stack.push(neighbour);
        }
      });
    }
  }
  return ground;
}

function stampConductance(matrix, unknown, a, b, conductance) {
  const ia = unknown[a];
  const ib = unknown[b];
  if (ia >= 0) {
    matrix[ia][ia] += conductance;
  }
  if (ib >= 0) {
    matrix[ib][ib] += conductance;
  }
  if (ia >= 0 && ib >= 0) {
    matrix[ia][ib] -= conductance;
    matrix[ib][ia] -= conductance;
  }
}

function stampCurrent(rhs, unknown, a, b, amperes) {
  if (unknown[a] >= 0) {
    rhs[unknown[a]] += amperes;
  }
  if (unknown[b] >= 0) {
    rhs[unknown[b]] -= amperes;
  }
}

function stampSource(matrix, rhs, unknown, row, branch) {
  const ia = unknown[branch.a];
  const ib = unknown[branch.b];
  if (ia >= 0) {
    matrix[ia][row] += 1.0;
    matrix[row][ia] += 1.0;
  }
  if (ib >= 0) {
    matrix[ib][row] -= 1.0;
    matrix[row][ib] -= 1.0;
  }
  rhs[row] = branch.value;
}

function eliminate(matrix, rhs) {
  const size = rhs.length;
  for (let column = 0; column < size; column += 1) {
    let pivot = column;
    for (let row = column + 1; row < size; row += 1) {
      if (Math.abs(matrix[row][column]) > Math.abs(matrix[pivot][column])) {
        pivot = row;
      }
    }
    if (Math.abs(matrix[pivot][column]) < PIVOT_MINIMUM) {
      throw new ShortCircuit("the circuit has a short circuit or a loop of batteries");
    }
    [matrix[column], matrix[pivot]] = [matrix[pivot], matrix[column]];
    [rhs[column], rhs[pivot]] = [rhs[pivot], rhs[column]];
    for (let row = column + 1; row < size; row += 1) {
      const factor = matrix[row][column] / matrix[column][column];
      if (factor !== 0.0) {
        for (let k = column; k < size; k += 1) {
          matrix[row][k] -= factor * matrix[column][k];
        }
        rhs[row] -= factor * rhs[column];
      }
    }
  }
  const solution = new Array(size).fill(0.0);
  for (let row = size - 1; row >= 0; row -= 1) {
    let total = rhs[row];
    for (let k = row + 1; k < size; k += 1) {
      total -= matrix[row][k] * solution[k];
    }
    solution[row] = total / matrix[row][row];
  }
  return solution;
}

function solveOnce(network, lit) {
  const ground = grounds(network);
  const unknown = new Array(network.netCount).fill(-1);
  let count = 0;
  for (let net = 0; net < network.netCount; net += 1) {
    if (ground[net] !== net) {
      unknown[net] = count;
      count += 1;
    }
  }
  const sources = network.branches.filter((branch) => branch.kind === "battery");
  const size = count + sources.length;
  const matrix = Array.from({ length: size }, () => new Array(size).fill(0.0));
  const rhs = new Array(size).fill(0.0);
  network.branches.forEach((branch) => {
    if (branch.kind === "resistor") {
      stampConductance(matrix, unknown, branch.a, branch.b, 1.0 / branch.value);
    } else if (branch.kind === "switch" && branch.value > 0) {
      stampConductance(matrix, unknown, branch.a, branch.b, 1.0 / branch.value);
    } else if (branch.kind === "led" && lit.has(branch.partId)) {
      stampConductance(matrix, unknown, branch.a, branch.b, 1.0 / LED_SERIES_OHMS);
      stampCurrent(rhs, unknown, branch.a, branch.b, branch.value / LED_SERIES_OHMS);
    } else if (branch.kind === "led") {
      stampConductance(matrix, unknown, branch.a, branch.b, 1.0 / LED_OFF_OHMS);
    }
  });
  sources.forEach((branch, offset) => stampSource(matrix, rhs, unknown, count + offset, branch));
  const values = eliminate(matrix, rhs);
  const volts = Array.from({ length: network.netCount }, (_, net) => (unknown[net] >= 0 ? values[unknown[net]] : 0.0));
  const sourceAmperes = new Map(sources.map((branch, offset) => [branch.partId, values[count + offset]]));
  return { volts, sourceAmperes };
}

function branchAmperes(branch, solution, lit) {
  const drop = solution.volts[branch.a] - solution.volts[branch.b];
  if (branch.kind === "battery") {
    return solution.sourceAmperes.get(branch.partId);
  }
  if (branch.kind === "resistor") {
    return drop / branch.value;
  }
  if (branch.kind === "switch") {
    return branch.value > 0 ? drop / branch.value : 0.0;
  }
  return lit.has(branch.partId) ? (drop - branch.value) / LED_SERIES_OHMS : 0.0;
}

function nextLit(network, solution, lit) {
  const following = new Set();
  network.branches.forEach((branch) => {
    if (branch.kind !== "led") {
      return;
    }
    const drop = solution.volts[branch.a] - solution.volts[branch.b];
    const keep = lit.has(branch.partId) ? branchAmperes(branch, solution, lit) >= -STATE_EPSILON : drop > branch.value + STATE_EPSILON;
    if (keep) {
      following.add(branch.partId);
    }
  });
  return following;
}

function sameSet(left, right) {
  return left.size === right.size && [...left].every((value) => right.has(value));
}

export function solve(state) {
  const network = buildNetwork(state);
  let lit = new Set();
  let solution = solveOnce(network, lit);
  for (let step = 0; step < MAX_LED_STEPS; step += 1) {
    const following = nextLit(network, solution, lit);
    if (sameSet(following, lit)) {
      break;
    }
    lit = following;
    solution = solveOnce(network, lit);
  }
  return Object.fromEntries(
    network.branches.map((branch) => [
      branch.partId,
      {
        volts: solution.volts[branch.a] - solution.volts[branch.b] + 0.0,
        amperes: branchAmperes(branch, solution, lit) + 0.0,
      },
    ]),
  );
}
