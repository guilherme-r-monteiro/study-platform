r"""F3 – Mede a busca contra o conjunto de teste (questoes\teste\questoes.jsonl).

Para cada questão cuja obra está na base, consulta com o enunciado (em português, como vem da prova) e mede:
- fonte@k: a obra do gabarito aparece entre os k primeiros resultados (busca aberta, sem filtro);
- pagina@k: com a busca filtrada na obra citada no enunciado, a página do gabarito (±1) aparece entre os k primeiros.
  Só conta onde a página é comparável: PNA2 (3ª ed., igual à da base), TUG 4ª ed., NCA3 por capítulo.
Saída: tabela na tela e questoes\teste\resultado_busca.jsonl.
Uso: .venv\Scripts\python.exe scripts\teste_busca.py [--k 8] [--limite N]
"""
import argparse, collections, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from search import Buscador, BASE

ap = argparse.ArgumentParser()
ap.add_argument("--k", type=int, default=8)
ap.add_argument("--limite", type=int)
ap.add_argument("--fontes", nargs="*", help="só estas obras (ex.: as da F7)")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
qs = [json.loads(l) for l in (BASE / "questoes" / "teste" / "questoes.jsonl").open(encoding="utf-8")]
qs = [q for q in qs if not q["codigo"].endswith("*") and (not a.fontes or q["codigo"] in a.fontes)][: a.limite]
b = Buscador()


# F7: página não comparável (edição diferente da base, ou citação por regra/artigo/item)
SEM_PAGINA = {"AN", "COLREG", "LESTA", "RLESTA", "L2180", "LC97", "P37", "CIS", "SMCP", "LAR", "ROTEIRO",
              "N201", "N202", "N204", "N302", "N311", "N601", "N602", "N112", "SFTM", "REB", "EROG"}


def comparavel(q):
    if q["codigo"] in SEM_PAGINA:
        return False
    if q["codigo"] == "PNA2":
        return q["edicao"] in (3, None) and q["paginas"]
    if q["codigo"] == "TUG":
        return q["edicao"] == 4 and q["paginas"]
    if q["codigo"] in ("NCA3", "NCA1"):
        return bool(re.search(r"cap(?:itulo|\.)?\s*\d+", q["referencia"], re.I))
    return bool(q["paginas"])


def acerta_pagina(q, rotulos):
    if q["codigo"] in ("NCA3", "NCA1"):
        cap = re.search(r"cap(?:itulo|\.)?\s*(\d+)", q["referencia"], re.I).group(1)
        return any(r and r.split("-")[0] == cap for r in rotulos)
    alvo = {int(p.split("-")[-1]) for p in q["paginas"] if p.split("-")[-1].isdigit()}
    vals = [int(r.split("-")[-1]) for r in rotulos if r and r.split("-")[-1].isdigit()]
    return any(abs(v - t) <= 1 for v in vals for t in alvo)


res, agg = [], collections.defaultdict(lambda: collections.Counter())
for n_, q in enumerate(qs, 1):
    consulta = re.sub(r"\s+", " ", q["enunciado"])[:1500]
    _, aberta = b.buscar(consulta, a.k)
    _, filtrada = b.buscar(consulta, a.k, fontes=[q["codigo"]])
    hit_f = q["codigo"] in [r[1] for r in aberta]
    comp = comparavel(q)
    hit_p = acerta_pagina(q, [r[3] for r in filtrada]) if comp else None
    g = agg[q["codigo"]]
    g["n"] += 1; g["fonte"] += hit_f
    if comp:
        g["comp"] += 1; g["pagina"] += hit_p
    res.append({"id": q["id"], "codigo": q["codigo"], "fonte_ok": hit_f, "pagina_ok": hit_p,
                "top_aberta": [f"{r[1]} p.{r[2]}" for r in aberta[:3]], "top_filtrada": [f"p.{r[2]}/{r[3]}" for r in filtrada[:5]]})
    if n_ % 50 == 0:
        print(f"  {n_}/{len(qs)}", flush=True)
(BASE / "questoes" / "teste" / "resultado_busca.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in res), encoding="utf-8")
tot = collections.Counter()
print(f"\n| Obra | Questões | fonte@{a.k} (aberta) | Comparáveis | página@{a.k} (filtrada) |\n|---|---:|---:|---:|---:|")
for c, g in sorted(agg.items(), key=lambda x: -x[1]["n"]):
    tot.update(g)
    pc = f"{g['pagina']}/{g['comp']} ({100*g['pagina']/g['comp']:.0f}%)" if g["comp"] else "–"
    print(f"| {c} | {g['n']} | {g['fonte']} ({100*g['fonte']/g['n']:.0f}%) | {g['comp']} | {pc} |")
print(f"| **Total** | {tot['n']} | {tot['fonte']} ({100*tot['fonte']/tot['n']:.0f}%) | {tot['comp']} | {tot['pagina']}/{tot['comp']} ({100*tot['pagina']/max(1,tot['comp']):.0f}%) |")
