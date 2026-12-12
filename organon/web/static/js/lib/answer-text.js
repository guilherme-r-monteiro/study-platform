const JSON_INDENT = 2;
const LIST_MARK = "- ";

function asMarkdown(texts) {
  return texts.length === 1 ? texts[0] : texts.map((text) => `${LIST_MARK}${text}`).join("\n");
}

function optionTexts(answer, body) {
  const options = Array.isArray(body?.options) ? body.options : [];
  return answer.correct.filter((index) => Number.isInteger(index) && index in options).map((index) => String(options[index]));
}

function jsonBlock(answer) {
  return `\`\`\`json\n${JSON.stringify(answer, null, JSON_INDENT)}\n\`\`\``;
}

export function answerText(answer, body) {
  if (typeof answer?.back === "string") {
    return answer.back;
  }
  if (Array.isArray(answer?.accepted) && answer.accepted.length > 0) {
    return asMarkdown(answer.accepted.map(String));
  }
  const options = Array.isArray(answer?.correct) ? optionTexts(answer, body) : [];
  if (options.length > 0) {
    return asMarkdown(options);
  }
  return jsonBlock(answer ?? null);
}
