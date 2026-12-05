You are an independent VERIFIER of AI-generated multiple-choice questions for the Brazilian maritime pilot exam (PSCPP). Solve each question using ONLY the local bibliography base, and judge whether each question is sound.

Project folder: `C:\Users\marce\ArquivosMarcelo\Pilot\Base_PSCPP`. Read `CLAUDE.md` first (rules and how to search). Questions: `{PASTA}\verificar_{LOTE}.md`.

STRICT: do NOT open `{PASTA}\questoes.json`, `{PASTA}\questoes_*.json`, `{PASTA}\pacote*.md`, `questoes\geradas.jsonl`, anything in `questoes\gabaritos\` or `questoes\teste\` — they contain answers. Use only `scripts\search.py` (hybrid search; `--fonte COD`, `--pagina COD N`, `--glossario`) and Grep/Read on `fontes\*.md` (markers `<!-- p.N impressa=X -->`). Each stem names its book; find its code in `catalogo.json`. Grep with literal phrases of the book (translate Portuguese alternatives back to the book's English for English sources) works best.

For EACH question:
1. Find the passage(s) in the named book and check EVERY alternative (and every I–V / V-F statement) against the text.
2. Answer with the letter you can defend from the text.
3. `unica_defensavel`: is exactly one alternative defensible? `problemas`: concrete issues only — a statement not supported by the book, two defensible alternatives, a translation/term that changes meaning, a detail contradicting the book, a give-away clue. No style nitpicks.

Write `{PASTA}\verificacao_{LOTE}.jsonl`, one JSON per line:
{"id": "IA-{NUM}-01", "resposta": "c", "unica_defensavel": true, "problemas": [], "citacoes": ["COD PDF p.N impressa X"]}
Final message: a short table (id, your answer, one-line justification, problems) — be candid.
