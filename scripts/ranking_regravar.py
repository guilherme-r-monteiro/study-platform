"""Ranking dos tópicos para REFAZER a gravação: pior desempenho recente × importância, só simulados 214 em diante.

Para cada tópico da planilha de giros (Matéria Nova e Antiga; a coluna Tipo permite filtrar):

1. Questões do tópico: questões do curso (SP) dos simulados ≥ 214, no capítulo do tópico (classificação dos agentes,
   q.obra + q.secao). Entre os tópicos do mesmo capítulo, a questão vai para o tópico cujo número bate com a
   referência do gabarito:
   - "Sec. 7.3.2", "item 6.1.1", "Regras 13, 17 e 18"… contra o título do tópico ("Cap 7.3", "Cap 12 - Item 23",
     "itens 5.2 ao 5.25", "Regra 02, 36 e 37");
   - vence o número mais específico.
   Sem número que decida, vai pela semelhança de texto (enunciado + referência × título + gravação transcrita do
   tópico). A coluna "Como foi ligada" diz qual regra valeu, questão por questão.
2. Peso por recência, linear: simulado 214 vale 1, 215 vale 2, …, 223 vale 10.
3. Desempenho ponderado = (Σ peso·acerto + K·ref) / (Σ peso + K). Aqui K = 2 questões de peso médio, e ref = acerto
   ponderado do capítulo, suavizado para o da obra, e este para o seu geral (≥ 214). Uma questão só não decide.
4. Importância = nº de questões do tópico nos simulados ≥ 214.
5. Prioridade = (1 − desempenho ponderado) × importância ≈ quantas questões desse tópico você erraria, pelo
   que foi cobrado. Ordem: prioridade decrescente.
   A coluna "Desempenho ponderado" sozinha dá o ranking só por desempenho.

Uso:  .venv\\Scripts\\python.exe scripts\\ranking_regravar.py [saida.xlsx]
Só lê o banco. Vetores: desempenho/vetores_questoes.npz e desempenho/vetores_topicos_ranking.npz (gerado por
scripts/ranking_materia_nova.py).
"""
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pscpp import config, desempenho, indice  # noqa: E402
from ranking_materia_nova import consulta, norm, rotulo_item  # noqa: E402

DESDE = 214
K_QUESTOES = 2

NUM = r"\d+(?:\.\d+)*"
RE_LISTA = re.compile(rf"(?i)\b(?:sec\.?|se[cç](?:[aã]o|[oõ]es)|subitens|subitem|itens|item|regras?|rules?|art(?:igos?|s?\.)?|§+|par[aá]grafos?)"
                      rf"\s*((?:{NUM})(?:\s*(?:,|e|a|ao|até|to|-|–)\s*(?:{NUM}))*)")
RE_CAP = re.compile(r"(?i)\bcap(?:[ií]tulo|\.)?\s*(\d+)\s*[-–]?\s*(?:item|itens)\s*(\d+)")  # "Cap 12 - Item 23" = 12.23
RE_CAP_NUM = re.compile(rf"(?i)\bcap(?:[ií]tulo|\.)?\s*({NUM}(?:\s*(?:,|\be\b|\ba\b|\bao\b|até)\s*{NUM})*)")


def _tupla(s):
    return tuple(int(x) for x in s.split("."))


def _lista(txt):
    """'5.2 ao 5.25' → [(5,2)..(5,25)] como faixa; '13, 17 e 18' → três números."""
    partes = re.split(r"\s*(,|\be\b|\ba\b|\bao\b|até|\bto\b|-|–)\s*", txt)
    nums, faixas, i = [], [], 0
    toks = [p for p in partes if p and p.strip()]
    while i < len(toks):
        t = toks[i]
        if re.fullmatch(NUM, t):
            if i + 2 < len(toks) and toks[i + 1].strip().lower() in ("a", "ao", "até", "to", "-", "–") and re.fullmatch(NUM, toks[i + 2]):
                faixas.append((_tupla(t), _tupla(toks[i + 2])))
                i += 3
                continue
            nums.append(_tupla(t))
        i += 1
    return [(n, n) for n in nums] + faixas


def numeros_topico(titulo):
    out = [((int(c), int(i)), (int(c), int(i))) for c, i in RE_CAP.findall(titulo)]  # "Cap 12 - Item 23" = 12.23
    if out:
        return out
    for m in RE_LISTA.finditer(titulo):
        out += _lista(m.group(1))
    if not out:
        for m in RE_CAP_NUM.finditer(titulo):
            out += _lista(m.group(1))
    return out


def numeros_ref(ref):
    out = []
    for cap, it in RE_CAP.findall(ref or ""):
        out.append((int(cap), int(it)))
    for m in RE_LISTA.finditer(ref or ""):
        for lo, hi in _lista(m.group(1)):
            out.append(lo)
            if hi != lo:
                out.append(hi)
    return out


def casa(r, faixa):
    """Profundidade do casamento do número da referência com a faixa do tópico (0 = não casa)."""
    lo, hi = faixa
    if lo == hi:
        return len(lo) if r[:len(lo)] == lo else 0
    d = len(lo)
    return d if lo <= r[:d] <= hi[:d] else 0


def main(saida):
    con = sqlite3.connect(f"file:{config.DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    tops = [dict(r) for r in con.execute("SELECT id, titulo, tipo, obra, capitulo FROM giro_topico WHERE obra IS NOT NULL")]
    por_grupo = defaultdict(list)
    for t in tops:
        t["nums"] = numeros_topico(t["titulo"])
        por_grupo[(t["obra"], t["capitulo"])].append(t)

    cache_t = config.BASE / "desempenho" / "vetores_topicos_ranking.npz"
    vt = {int(k): v for k, v in np.load(cache_t).items()} if cache_t.exists() else {}
    falta = [t for t in tops if t["id"] not in vt]
    for t, v in zip(falta, indice.vetores([t["titulo"] for t in falta]) if falta else []):
        vt[t["id"]] = v

    qs = [dict(r) for r in con.execute(f"""SELECT id, obra, secao, simulado, texto, referencia FROM questao
             WHERE origem = 'SP' AND simulado >= {DESDE} AND COALESCE(texto, '') != ''
               AND id NOT IN (SELECT questao FROM questao_invalida)""")]
    cache_q = config.BASE / "desempenho" / "vetores_questoes.npz"
    vq = dict(np.load(cache_q)) if cache_q.exists() else {}
    falta_q = [q for q in qs if q["id"] not in vq]
    if falta_q:
        vq.update(zip([q["id"] for q in falta_q], indice.vetores([consulta(q["texto"], q["referencia"]) for q in falta_q])))

    resp = defaultdict(list)
    for qid, ac in con.execute(f"""SELECT r.questao, r.acerto FROM resposta r JOIN questao q ON q.id = r.questao
                                   WHERE q.simulado >= {DESDE} {desempenho.DE_SIMULADO}"""):
        resp[qid].append(ac or 0.0)

    peso = {q["id"]: q["simulado"] - DESDE + 1 for q in qs}
    w_medio = sum(peso.values()) / len(peso)
    K = K_QUESTOES * w_medio

    # questão → tópico
    dono, como = {}, {}
    com_capitulo = {o for (o, c) in por_grupo if c}
    for q in qs:
        g = por_grupo.get((q["obra"], q["secao"]))
        if not g:
            g = por_grupo.get((q["obra"], None))
            # um tópico sem capítulo, numa obra cujos outros tópicos têm capítulo, não absorve as questões dos
            # capítulos sem tópico (ex.: "Miguens III – Introdução"): ficam em "Sem tópico"
            if g and len(g) == 1 and q["obra"] in com_capitulo:
                g = None
        if not g:
            continue
        if len(g) == 1:
            dono[q["id"]], como[q["id"]] = g[0]["id"], "único tópico do capítulo"
            continue
        rn = numeros_ref(q["referencia"])
        melhor = []
        for t in g:
            ds = [casa(r, f) for r in rn for f in t["nums"]]
            ds = [d for d in ds if d]
            if ds:
                melhor.append(((max(ds), len(ds)), t))
        if melhor:
            topo = max(m[0] for m in melhor)
            empatados = [t for s, t in melhor if s == topo]
            t = max(empatados, key=lambda t: float(vq[q["id"]] @ vt[t["id"]]))
            dono[q["id"]], como[q["id"]] = t["id"], "número da referência" + (" + texto" if len(empatados) > 1 else "")
        else:
            t = max(g, key=lambda t: float(vq[q["id"]] @ vt[t["id"]]))
            dono[q["id"]], como[q["id"]] = t["id"], "semelhança de texto"

    # acerto ponderado de referência: capítulo → obra → geral
    def soma(ids):
        sw = sa = 0.0
        for i in ids:
            for a in resp.get(i, []):
                sw += peso[i]
                sa += peso[i] * a
        return sw, sa

    p_geral = (lambda s: s[1] / s[0] if s[0] else 0.0)(soma(peso))
    por_obra, por_cap = defaultdict(list), defaultdict(list)
    for q in qs:
        por_obra[q["obra"]].append(q["id"])
        if q["id"] in dono:
            t = next(t for t in tops if t["id"] == dono[q["id"]])
            por_cap[(t["obra"], t["capitulo"])].append(q["id"])

    def suave(ids, ref):
        sw, sa = soma(ids)
        return (sa + K * ref) / (sw + K)

    das_q = defaultdict(list)
    for qid, tid in dono.items():
        das_q[tid].append(qid)
    linhas = []
    for t in tops:
        ids = das_q.get(t["id"], [])
        if not ids:
            continue
        ref = suave(por_cap[(t["obra"], t["capitulo"])], suave(por_obra[t["obra"]], p_geral))
        sw, sa = soma(ids)
        d = (sa + K * ref) / (sw + K)
        n_resp = sum(len(resp.get(i, [])) for i in ids)
        acertos = sum(sum(resp.get(i, [])) for i in ids)
        gv, proprio, base, grav = cobertura(con, t["id"])
        linhas.append({
            "materia": desempenho.obra_nome(t["obra"]) or t["obra"], "item": rotulo_item(t["titulo"]), "tipo": t["tipo"],
            "questoes": len(ids), "desempenho": d, "prioridade": (1 - d) * len(ids), "topico": t["id"],
            "acertos": acertos, "respostas": n_resp, "ref": ref, "gravado": gv, "proprio": proprio, "base": base,
            "grav": grav, "titulo": t["titulo"],
            "simulados": ", ".join(sorted({str(next(q["simulado"] for q in qs if q["id"] == i)) for i in ids}))})
    linhas.sort(key=lambda x: (-x["prioridade"], x["desempenho"]))
    questoes = []
    nomes = {t["id"]: t["titulo"] for t in tops}
    for q in sorted(qs, key=lambda q: q["id"]):
        if q["id"] in dono:
            rs = resp.get(q["id"], [])
            questoes.append([q["id"], q["simulado"], peso[q["id"]], dono[q["id"]], nomes[dono[q["id"]]], como[q["id"]],
                             sum(rs) / len(rs) if rs else None, " ".join((q["referencia"] or "").split())[:160]])
    sem = []
    for q in sorted((q for q in qs if q["id"] not in dono), key=lambda q: (q["obra"], q["secao"] or "", q["id"])):
        rs = resp.get(q["id"], [])
        sem.append([desempenho.obra_nome(q["obra"]) or q["obra"], q["secao"] or "—", q["id"], q["simulado"],
                    sum(rs) / len(rs) if rs else None, " ".join((q["referencia"] or "").split())[:160]])
    escrever(linhas, questoes, sem, saida)
    return linhas, questoes, sem


def cobertura(con, tid):
    """(% gravado do item, % coberto só pela gravação do tópico, base, 'transcritas/total') — como no ranking anterior."""
    base = "título"
    secs = [r[0] for r in con.execute("SELECT DISTINCT secao FROM topico_secao WHERE topico = ? AND origem = 'titulo'", (tid,))]
    if not secs:
        base = "gravação"
        secs = [r[0] for r in con.execute("SELECT DISTINCT secao FROM topico_secao WHERE topico = ?", (tid,))]
    chaves = [r[0] for r in con.execute("SELECT chave FROM gravacao_unica WHERE topico = ?", (tid,))]
    feitas = sum(1 for c in chaves if con.execute("""SELECT 1 FROM gravacao g JOIN transcricao x ON x.caminho = g.caminho
                     WHERE lower(g.nome) || '|' || g.bytes = ? LIMIT 1""", (c,)).fetchone())
    grav = f"{feitas}/{len(chaves)}"
    if not secs:
        return None, None, "—", grav
    m = ",".join("?" * len(secs))
    gv, tot = con.execute(f"SELECT COALESCE(SUM(gravado), 0), COALESCE(SUM(chars), 0) FROM biblio_secao WHERE id IN ({m})", secs).fetchone()
    pars = con.execute(f"SELECT id, length(texto) FROM biblio_paragrafo WHERE secao IN ({m})", secs).fetchall()
    total = sum(c for _, c in pars)
    cobre = 0
    if chaves and total:
        ouv = {r[0] for r in con.execute(f"""SELECT DISTINCT o.paragrafo FROM biblio_ouvido o JOIN janela j ON j.id = o.janela
                 WHERE j.chave IN ({','.join('?' * len(chaves))})""", chaves)}
        cobre = sum(c for pid, c in pars if pid in ouv)
    return (gv / tot if tot else None), (cobre / total if total else None), base, grav


def escrever(linhas, questoes, sem, saida):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    def cabecalho(ws, cab, larg):
        ws.append(cab)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="0F2440")
            c.alignment = Alignment(wrap_text=True, vertical="center")
        for i, w in enumerate(larg, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.freeze_panes = "B2"

    wb = Workbook()
    ws = wb.active
    ws.title = "Regravar"
    cabecalho(ws, ["#", "Matéria", "Capítulo / item / subitem", "Tipo", "Questões (sim. ≥ 214)", "Desempenho ponderado",
                   "Prioridade (erros esperados)", "Tópico nº", "Acertos", "Respostas", "Referência do capítulo",
                   "Simulados", "% gravado", "% coberto só pela gravação do tópico", "Base do %",
                   "Gravações do tópico transcritas", "Título na planilha"],
              [5, 30, 46, 13, 11, 13, 13, 9, 9, 10, 12, 22, 10, 13, 10, 12, 60])
    for i, x in enumerate(linhas, 1):
        ws.append([i, x["materia"], x["item"], x["tipo"], x["questoes"], x["desempenho"], x["prioridade"], x["topico"],
                   x["acertos"], x["respostas"], x["ref"], x["simulados"], x["gravado"], x["proprio"], x["base"],
                   x["grav"], x["titulo"]])
    for row in ws.iter_rows(min_row=2):
        for idx in (5, 10, 12, 13):
            row[idx].number_format = "0%"
        row[6].number_format = "0.00"
    ws.auto_filter.ref = ws.dimensions

    wq = wb.create_sheet("Questões")
    cabecalho(wq, ["Questão", "Simulado", "Peso", "Tópico nº", "Tópico", "Como foi ligada", "Acerto", "Referência do gabarito (início)"],
              [12, 9, 6, 9, 50, 22, 8, 90])
    for r in questoes:
        wq.append(r)
    for row in wq.iter_rows(min_row=2):
        row[6].number_format = "0%"
    wq.auto_filter.ref = wq.dimensions
    if sem:
        ws2 = wb.create_sheet("Sem tópico")
        cabecalho(ws2, ["Matéria (sem tópico na planilha para este capítulo)", "Capítulo", "Questão", "Simulado", "Acerto",
                        "Referência do gabarito (início)"], [34, 12, 12, 9, 8, 90])
        for r in sem:
            ws2.append(r)
        for row in ws2.iter_rows(min_row=2):
            row[4].number_format = "0%"
        ws2.auto_filter.ref = ws2.dimensions
    nota = wb.create_sheet("Como ler")
    for linha in (__doc__ or "").strip().splitlines():
        nota.append([linha])
    nota.column_dimensions["A"].width = 120
    wb.save(saida)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    saida = Path(args[0] if args else Path.home() / "ArquivosMarcelo" / "Claude" / "Ranking_Regravar_Simulados_214.xlsx")
    ls, qs, sem = main(saida)
    from collections import Counter
    print(f"{len(ls)} tópicos com questões; {len(qs)} questões ligadas, {len(sem)} sem tópico → {saida}")
    print(Counter(r[5] for r in qs))
    for i, x in enumerate(ls[:30], 1):
        print(f"{i:2d} P={x['prioridade']:.2f} D={x['desempenho']:.0%} n={x['questoes']:2d} {x['acertos']:.0f}/{x['respostas']} "
              f"próp={'—' if x['proprio'] is None else format(x['proprio'], '.0%'):>4} {x['tipo'].split()[-1][:6]:6} | {x['materia'][:24]:24} | {x['item'][:55]}")
