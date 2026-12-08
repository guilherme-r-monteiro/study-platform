const QUOTE_TEST_ID = "source-quote";
const COMBINING = /\p{Mn}/gu;
const WHITE_SPACE = /\s/;
const SPACE = " ";

function fold(char) {
  return char.normalize("NFKD").toUpperCase().toLowerCase().normalize("NFKD").replace(COMBINING, "");
}

function textNodes(root) {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) {
    nodes.push(walker.currentNode);
  }
  return nodes;
}

function foldedText(nodes) {
  let text = "";
  const spans = [];
  for (const node of nodes) {
    let offset = 0;
    for (const char of node.data) {
      const start = offset;
      offset += char.length;
      const previous = spans.at(-1);
      const length = text.length;
      for (const part of fold(char)) {
        const value = WHITE_SPACE.test(part) ? SPACE : part;
        if (value === SPACE && (!text || text.endsWith(SPACE))) {
          continue;
        }
        text += value;
        for (let unit = 0; unit < value.length; unit += 1) {
          spans.push({ node, start, end: offset });
        }
      }
      if (text.length === length && previous?.node === node) {
        previous.end = offset;
      }
    }
  }
  return { text, spans };
}

function segments(spans) {
  const bounds = new Map();
  for (const { node, start, end } of spans) {
    bounds.set(node, { start: bounds.get(node)?.start ?? start, end });
  }
  return [...bounds].filter(([node, { start, end }]) => node.data.slice(start, end).trim());
}

function wrap([node, { start, end }]) {
  const range = document.createRange();
  range.setStart(node, start);
  range.setEnd(node, end);
  const mark = document.createElement("mark");
  mark.dataset.testid = QUOTE_TEST_ID;
  range.surroundContents(mark);
}

function markQuote(container, quote) {
  const wanted = foldedText([document.createTextNode(quote)]).text.trimEnd();
  const { text, spans } = foldedText(textNodes(container));
  const found = wanted ? text.indexOf(wanted) : -1;
  if (found < 0) {
    return 0;
  }
  const matched = segments(spans.slice(found, found + wanted.length));
  matched.forEach(wrap);
  return matched.length;
}

export function markQuotes(container, quotes) {
  return quotes.reduce((count, quote) => count + markQuote(container, quote), 0);
}
