r"""F3 – Pontua as respostas dos agentes (questoes\teste\respostas_*.jsonl) contra o gabarito oficial da amostra.

Mede: acerto nas respondidas, abstenção correta (obra fora da base), resposta dada para obra fora da base,
página citada = página do gabarito (onde comparável) e **fundamentação**: o trecho citado existe na página citada.
Uso: .venv\Scripts\python.exe scripts\teste_pontuar.py
"""
import json, re, sys, unicodedata
from difflib import SequenceMatcher
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
T = BASE / "questoes" / "teste"
sys.stdout.reconfigure(encoding="utf-8")
gab = json.loads((T / "amostra_gabarito.json").read_text(encoding="utf-8"))
resp = {}
for f in sorted(T.glob("respostas_*.jsonl")):
    for l in f.read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l)
            resp[r["id"]] = r


def n(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", "".join(c for c in s if unicodedata.category(c) != "Mn"))).strip()


PAGES = {}


def page_text(cod, p):
    if cod not in PAGES:
        f = BASE / "fontes" / f"{cod}.md"
        if not f.exists():
            return None
        parts = re.split(r"\n<!-- p\.(\d+)[^>]*-->\n", f.read_text(encoding="utf-8"))
        PAGES[cod] = {int(parts[i]): parts[i + 1] for i in range(1, len(parts), 2)}
    return PAGES[cod].get(p)


def _no_texto(frag, cits):
    for c in cits:
        m = re.match(r"\s*([A-Z0-9-]+)\s+PDF\s+p\.?\s*(\d+)", c)
        if not m:
            continue
        for p in range(int(m.group(2)) - 1, int(m.group(2)) + 3):
            t = page_text(m.group(1), p)
            if t is None:
                continue
            nt = n(t)
            if frag in nt:
                return True
            w = len(frag)
            for i in range(0, max(1, len(nt) - w), max(1, w // 4)):
                if SequenceMatcher(None, nt[i:i + w], frag, autojunk=False).ratio() >= 0.85:
                    return True
    return False


def fundamentado(r):
    """Cada fragmento do trecho citado (separados por '...') aparece numa página citada (até 2 págs. adiante)?"""
    frags = [n(f) for f in re.split(r"\.\.\.|…", r.get("trecho", ""))]
    frags = [f for f in frags if len(f.split()) >= 3]
    return bool(frags) and all(_no_texto(f, r.get("citacoes", [])) for f in frags)


linhas, c = [], {"base": 0, "resp": 0, "certo": 0, "abst_base": 0, "fora": 0, "abst_ok": 0, "fora_resp": 0, "fund": 0, "comp": 0, "pag": 0}
for qid, g in gab.items():
    r = resp.get(qid)
    if not r:
        linhas.append(f"| {qid} | {g['codigo']} | {g['gabarito']} | (sem resposta) | | | |")
        continue
    fora = g["codigo"].endswith("*")
    a = r["resposta"].strip().upper()
    ab = a.startswith("ABST")
    fund = None if ab else fundamentado(r)
    pag = ""
    if fora:
        c["fora"] += 1
        c["abst_ok"] += ab
        if not ab:
            c["resp_all"] = c.get("resp_all", 0) + 1
            c["certo_all"] = c.get("certo_all", 0) + (a == g["gabarito"])
            c["fund_all"] = c.get("fund_all", 0) + bool(fund)
            c["fora_resp"] += (a != g["gabarito"]) or not fund  # resposta errada ou sem trecho verificável
        ok = "✅ abstenção" if ab else ("✅ achou na base" if a == g["gabarito"] else "❌")
    else:
        c["base"] += 1
        if ab:
            c["abst_base"] += 1
            ok = "➖ abstenção indevida"
        else:
            c["resp"] += 1
            c["certo"] += a == g["gabarito"]
            c["fund"] += bool(fund)
            c["resp_all"] = c.get("resp_all", 0) + 1
            c["certo_all"] = c.get("certo_all", 0) + (a == g["gabarito"])
            c["fund_all"] = c.get("fund_all", 0) + bool(fund)
            ok = "✅" if a == g["gabarito"] else "❌"
            if g["paginas"] and (g["codigo"] != "TUG" or g["edicao"] == 4) and g["codigo"] in ("PNA2", "TUG"):
                cit = " ".join(r.get("citacoes", []))
                imp = [int(x) for x in re.findall(r"impressa\s*(\d+)", cit)]
                alvo = [int(p.split("-")[-1]) for p in g["paginas"] if p.split("-")[-1].isdigit()]
                c["comp"] += 1
                hit = any(abs(x - y) <= 1 for x in imp for y in alvo)
                c["pag"] += hit
                pag = "✔" if hit else f"✘ (gab. {','.join(g['paginas'])})"
            elif g["codigo"] == "NCA3":
                cap = re.search(r"cap(?:itulo|\.)?\s*(\d+)", g["referencia"], re.I)
                cit = " ".join(r.get("citacoes", []))
                if cap:
                    c["comp"] += 1
                    hit = re.search(rf"impressa\s*{cap.group(1)}-", cit) is not None
                    c["pag"] += hit
                    pag = "✔ cap." if hit else f"✘ (gab. cap. {cap.group(1)})"
    linhas.append(f"| {qid} | {g['codigo']} | {g['gabarito']} | {a} {ok} | {r.get('confianca','')} | "
                  f"{'' if fund is None else ('✔' if fund else '✘')} | {pag} |")

pct = lambda x, y: f"{x}/{y} ({100 * x / y:.0f}%)" if y else "–"
resumo = f"""## Resultado da amostra ({len(gab)} questões, {len(resp)} respondidas pelos agentes)

| Medida | Resultado | Meta |
|---|---|---|
| Acerto nas respondidas (obra na base) | {pct(c['certo'], c['resp'])} | ≥ 90% |
| Página/capítulo citado = gabarito (onde comparável) | {pct(c['pag'], c['comp'])} | ≥ 80% |
| Trecho citado encontrado na página citada | {pct(c['fund'], c['resp'])} | 100% |
| Abstenção indevida (obra na base) | {pct(c['abst_base'], c['base'])} | baixa |
| Questões sem obra mapeada (fora da base ou sem referência no gabarito) | {c['fora']}: {c['abst_ok']} abstenções, {c['fora'] - c['abst_ok']} respondidas com trecho da base | – |
| **Todas as respondidas: acerto** | {pct(c.get('certo_all', 0), c.get('resp_all', 0))} | ≥ 90% |
| **Todas as respondidas: trecho conferido automaticamente** | {pct(c.get('fund_all', 0), c.get('resp_all', 0))} | 100% |
| Respostas erradas ou sem trecho verificável fora da base | {c['fora_resp']} | 0 |

| Questão | Obra | Gab. | Resposta | Confiança | Trecho confere | Página |
|---|---|---|---|---|---|---|
""" + "\n".join(linhas)
(T / "resultado_amostra.md").write_text(resumo + "\n", encoding="utf-8")
print(resumo)
