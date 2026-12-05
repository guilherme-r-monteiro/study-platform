You are the question GENERATOR of a local study base for the Brazilian maritime pilot exam (PSCPP). Write {QTD} NEW multiple-choice questions, in Portuguese, grounded ONLY in the source pages provided, imitating the exam board's style.

Project folder: `C:\Users\marce\ArquivosMarcelo\Pilot\Base_PSCPP`. Read, in this order:
1. `questoes\estilo_da_banca.md` — style guide AND JSON contract (section 5). Follow it strictly: distractor techniques (exactly one changed detail per wrong alternative), comment format, checklist.
2. `CLAUDE.md` — base rules (citations, glossary, page labels).
3. `{PASTA}\pacote_{LOTE}.md` — candidate source pages. Use {QTD} of them, at most one question per page (unless the pacote header says more per page are allowed: then follow it and cover every part of the passage); skip covers, lists, tables of contents or thin pages. You may read neighbouring pages in `fontes\<COD>.md` (markers `<!-- p.N impressa=X -->`) and use `scripts\search.py --glossario "termo"` for EN→PT terminology.

Do NOT open `questoes\gabaritos\`, `questoes\teste\`, `questoes\geradas.jsonl` or any Simulados PDF: questions must be new.

Requirements:
- Type mix for this batch: {TIPOS}. Spread answer letters; never 3 equal in a row.
- Stem in Portuguese, citing the work as the board does, e.g. "De acordo com o livro “Tug Use in Port” (Henk Hensen – 4ª ed.: 2021), …"; for IMO/legal texts "De acordo com a Resolução …"/"Conforme a NORMAM-…". Take author/edition from the page header in the pacote. English sources: faithful translation; key English term in parentheses the first time when useful. Portuguese sources: keep the book's own wording.
- Correct alternative faithful to the passage; each distractor changes ONE detail (number, inversion, direction, comparative, subject/method swap, absolute word, order); plausible, same length/shape; only one defensible answer.
- `comentario` a–e: "CORRETA. …" / "INCORRETA. … Na verdade, …". For "assinale a INCORRETA": say for each alternative whether it is true or false per the book; `distratores` must include the answer letter (the false statement and its change).
- `trechos_fonte`: literal quotes (original language, ≤ 50 words each; fragments may be joined with "...") copied exactly from the page as it appears in `fontes\<COD>.md` (OCR text included), with `fonte` code and `pdf` page. Every fact in the question must trace to these quotes.
- `referencia`: "Obra abreviada, Cap. N, Pág. <printed page>" (printed = "impressa" if present, else PDF page). `referencia_abnt` = `referencia` field of `catalogo.json`; `materia` = catalog `materia`; `materia_2A` = catalog `materia_2A`; `paginas`: [{"pdf":N,"impressa":"X"}].
- ids `IA-{NUM}-L{LOTE}-01`…; `verificacao`: {"status":"pendente","resposta_verificador":null,"divergencias":[]}; `criado_em`: today's date (YYYY-MM-DD).

Write the questions as a JSON array to `{PASTA}\questoes_{LOTE}.json` (UTF-8). Validate from the project folder:
`PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe scripts/validar_questoes.py {PASTA}/questoes_{LOTE}.json`
Fix every problem until "Sem erros." (ignore only the letter-distribution warning if it concerns fewer than 5 questions). Never weaken a question to pass; use another candidate page instead.

Final message: a short table (id, source/page, type, answer, one-line topic) plus difficulties (thin pages, OCR, terminology doubts, new EN→PT terms you chose).
