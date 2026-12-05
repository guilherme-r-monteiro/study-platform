"""Relatório de qualidade da ingestão -> RELATORIO_INGESTAO.md (sem reproduzir conteúdo dos livros além de 1 linha de amostra)."""
import json, random, re, sqlite3, sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")
con = sqlite3.connect(BASE / "indice" / "base.sqlite")
cat = json.loads((BASE / "catalogo.json").read_text(encoding="utf-8"))
rows = {r[0]: r for r in con.execute("SELECT codigo, materia, paginas, paginas_ocr, qualidade, ingerido_em FROM fontes")}

out = ["# Relatório de ingestão — matérias novas (F1)\n",
       "Gerado por `scripts/relatorio.py`. Amostras: 3 páginas sorteadas por fonte, para conferência no PDF.\n",
       "| Código | Matéria | Págs. | Modo | Página impressa | OCR feito | OCR pendente | Vazias | Trechos |",
       "|---|---|---:|---|---|---:|---:|---:|---:|"]
pend, falt = [], []
random.seed(7)
amostras = []
for it in cat:
    c = it["codigo"]
    if c not in rows or not rows[c][4]:
        falt.append(c)
        continue
    q = json.loads(rows[c][4])
    np_ = len(q.get("ocr_pendente", []))
    if np_:
        pend.append((c, np_))
    out.append(f"| {c} | {rows[c][1]} | {rows[c][2]} | {q['modo']} | {q['pagina_impressa']} | {q['ocr_paginas']} | "
               f"{np_} | {q['paginas_vazias']} | {q['trechos']} |")
    md = (BASE / "fontes" / f"{c}.md").read_text(encoding="utf-8")
    pages = re.split(r"\n<!-- (p\.\d+[^>]*) -->\n", md)[1:]
    pairs = [(pages[i], pages[i + 1]) for i in range(0, len(pages), 2) if len(pages[i + 1].strip()) > 200]
    for tag, txt in random.sample(pairs, min(3, len(pairs))):
        linha = re.sub(r"\s+", " ", txt).strip()[:110]
        amostras.append(f"- **{c}** {tag}: “{linha}…”")

out += ["", f"**Fontes no catálogo:** {len(cat)} · **ingeridas:** {len(cat) - len(falt)}"
        + (f" · **faltando:** {', '.join(falt)}" if falt else ""), ""]
if pend:
    out += ["## OCR pendente", "", ", ".join(f"{c} ({n} págs.)" for c, n in pend), ""]
out += ["## Amostras para conferência", "", "Abra o PDF na página indicada e confira se o texto e a página impressa batem.", ""] + amostras
(BASE / "RELATORIO_INGESTAO.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print("\n".join(out[:4 + len(cat)]))
