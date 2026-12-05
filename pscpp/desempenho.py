"""Desempenho com drill-down. Números brutos e rastreáveis: acerto = acertos ÷ respostas.

Nós: 'geral' · 'e:<item do edital>' (matérias são os itens I..VII) · 'o:<obra>' · 'c:<obra>|<seção>' (lista as questões).
Fonte: 'todas' | 'curso' (questões SP) | 'ia' (questões IA). Só respostas de simulados (DE_SIMULADO).
Modo 'edital' (geral → matérias → itens → capítulos) ou 'bib' (geral → obras pela parcela da prova → capítulos).
Parcela da prova ('peso') = fatia das questões SP com peso de recência (`peso_meia_vida_simulados`).
"""
import json

from . import config

VALIDA = " AND q.id NOT IN (SELECT questao FROM questao_invalida)"  # contestadas ficam fora de toda conta
FONTE = {"todas": VALIDA, "curso": " AND q.origem = 'SP'" + VALIDA, "ia": " AND q.origem = 'IA'" + VALIDA}
# Desempenho = só simulados (planilha ou simulado resolvido na plataforma). Questões feitas no estudo (prática,
# revisão de questão) contam apenas para o giro (pscpp/agenda.py), nunca aqui.
DE_SIMULADO = " AND (r.origem = 'planilha' OR r.sessao IN (SELECT id FROM sessao WHERE tipo = 'simulado'))"
FONTE.update({k + "+sim": v + DE_SIMULADO for k, v in list(FONTE.items())})
ORDEM = "COALESCE(r.ordem, 100000), r.data"


def _filtro(no):
    if no == "geral":
        return "1=1", ()
    tipo, chave = no.split(":", 1)
    if tipo == "e":
        return "(q.edital = ? OR q.edital LIKE ?)", (chave, chave + ".%")
    if tipo == "o":
        return "q.obra = ?", (chave,)
    if tipo == "c":
        obra, sec = chave.split("|", 1)
        return "q.obra = ? AND COALESCE(q.secao, '') = ?", (obra, sec)
    raise ValueError(no)


def estat(con, onde, args, fonte="todas"):
    f = FONTE[fonte]
    seq = [a for (a,) in con.execute(f"SELECT r.acerto FROM resposta r JOIN questao q ON q.id = r.questao "
                                     f"WHERE r.acerto IS NOT NULL AND {onde}{f} ORDER BY {ORDEM}", args)]
    tot_sp = con.execute("SELECT COUNT(*) FROM questao WHERE origem = 'SP'").fetchone()[0] or 1
    n_sp = con.execute(f"SELECT COUNT(*) FROM questao q WHERE q.origem = 'SP' AND {onde}", args).fetchone()[0]
    ult = seq[-15:]
    return {"n": len(seq), "acertos": sum(seq), "acerto": (sum(seq) / len(seq)) if seq else None,
            "ultimas15": (sum(ult) / len(ult)) if ult else None, "peso": n_sp / tot_sp,
            "spark": [round(sum(seq[max(0, i - 9):i + 1]) / len(seq[max(0, i - 9):i + 1]), 3)
                      for i in range(max(0, len(seq) - 40), len(seq), 3)]}


def serie(con, onde, args, fonte="todas"):
    """Acerto por simulado do curso (respostas da planilha) e por dia (respostas na plataforma)."""
    f = FONTE[fonte]
    plan = [dict(r) for r in con.execute(
        f"""SELECT 'S' || q.simulado AS x, COUNT(*) n, AVG(r.acerto) acerto FROM resposta r JOIN questao q ON q.id = r.questao
            WHERE r.origem = 'planilha' AND {onde}{f} GROUP BY q.simulado ORDER BY q.simulado""", args)]
    web = [dict(r) for r in con.execute(
        f"""SELECT substr(r.data, 1, 10) AS x, COUNT(*) n, AVG(r.acerto) acerto FROM resposta r JOIN questao q ON q.id = r.questao
            WHERE r.origem = 'web' AND {onde}{f} GROUP BY 1 ORDER BY 1""", args)]
    return plan + web


def rotulo(con, no):
    if no == "geral":
        return "Geral"
    tipo, chave = no.split(":", 1)
    if tipo == "e":
        r = con.execute("SELECT titulo FROM edital WHERE id = ?", (chave,)).fetchone()
        return f"{chave} · {r[0]}" if r else chave
    if tipo == "o":
        return obra_nome(chave)
    obra, sec = chave.split("|", 1)
    return f"{obra} · {sec or 'sem capítulo'}"


_CAT = None


def obra_nome(cod):
    global _CAT
    if _CAT is None:
        _CAT = {c["codigo"]: c for c in json.load(open(config.CATALOGO, encoding="utf-8"))}
        try:
            import sys
            sys.path.insert(0, str(config.BASE / "scripts"))
            from desempenho import NOMES, FORA_NOMES  # nomes curtos já usados no painel antigo
            for k, v in {**FORA_NOMES, **NOMES}.items():
                _CAT.setdefault(k, {})["nome"] = v
        except Exception:
            pass
    c = _CAT.get(cod) or {}
    return c.get("nome") or cod


def caminho(con, no):
    """Migalhas: lista de (no, rotulo) do geral até o nó."""
    out = [no]
    if no.startswith("e:"):
        k = no[2:]
        while True:
            r = con.execute("SELECT pai FROM edital WHERE id = ?", (k,)).fetchone()
            if not r or not r[0]:
                break
            k = r[0]
            out.insert(0, "e:" + k)
    elif no.startswith("c:"):
        out.insert(0, "o:" + no[2:].split("|", 1)[0])
    if no != "geral":
        out.insert(0, "geral")
    return [{"no": n, "rotulo": rotulo(con, n)} for n in out]


def no_sql(con, no_, fonte="todas", pai=None):
    fonte = fonte if fonte.endswith("+sim") else fonte + "+sim"
    onde, args = _filtro(no_)
    res = {"no": no_, "rotulo": rotulo(con, no_), "caminho": caminho(con, no_), **estat(con, onde, args, fonte),
           "serie": serie(con, onde, args, fonte)}
    if pai and pai.startswith("e:") and no_.startswith("c:"):
        # capítulo visto dentro de um item do edital: migalhas passam pelo item
        res["caminho"] = caminho(con, pai) + [{"no": no_, "rotulo": res["rotulo"]}]
    f = FONTE[fonte]
    filhos, tipo_filhos = [], None
    if no_ == "geral":
        tipo_filhos = "materia"
        filhos = ["e:" + r[0] for r in con.execute("SELECT id FROM edital WHERE nivel = 0 ORDER BY ordem")]
    elif no_.startswith("e:"):
        tipo_filhos = "item"
        filhos = ["e:" + r[0] for r in con.execute("SELECT id FROM edital WHERE pai = ? ORDER BY ordem", (no_[2:],))]
        filhos = [x for x in filhos if estat_n(con, x, fonte)]
        if not filhos:
            tipo_filhos = "capitulo"
            filhos = ["c:" + f"{o}|{s or ''}" for o, s in con.execute(
                f"SELECT q.obra, q.secao FROM questao q JOIN resposta r ON r.questao = q.id WHERE {onde}{f} "
                f"GROUP BY q.obra, q.secao ORDER BY COUNT(*) DESC", args)]
    elif no_.startswith("o:"):
        tipo_filhos = "capitulo"
        filhos = ["c:" + f"{o}|{s or ''}" for o, s in con.execute(
            f"SELECT q.obra, q.secao FROM questao q JOIN resposta r ON r.questao = q.id WHERE {onde}{f} "
            f"GROUP BY q.obra, q.secao", args)]
        filhos.sort(key=lambda c: _ordem_cap(c))
    if no_.startswith("c:"):
        res["questoes"] = questoes_do_no(con, onde, args, fonte)
    else:
        res["tipo_filhos"] = tipo_filhos
        res["filhos"] = []
        for x in filhos:
            o2, a2 = _filtro(x)
            e = estat(con, o2, a2, fonte)
            if e["n"]:
                res["filhos"].append({"no": x, "rotulo": rotulo(con, x), **e})
    return res


def estat_n(con, no_, fonte):
    onde, args = _filtro(no_)
    return con.execute(f"SELECT COUNT(*) FROM resposta r JOIN questao q ON q.id = r.questao WHERE {onde}{FONTE[fonte]}",
                       args).fetchone()[0]


def _ordem_cap(c):
    import re
    m = re.search(r"(\d+)", c.split("|", 1)[1])
    return (int(m.group(1)) if m else 9999, c)


def questoes_do_no(con, onde, args, fonte):
    rows = con.execute(f"""SELECT q.id, q.origem, q.simulado, q.gabarito, q.edital, substr(q.texto, 1, 140) inicio,
            r.resposta, r.acerto, r.origem AS r_origem, r.data, r.ordem, r.tempo_s
            FROM questao q JOIN resposta r ON r.questao = q.id
            WHERE {onde}{FONTE[fonte]} ORDER BY {ORDEM} DESC""", args).fetchall()
    por_q = {}
    for r in rows:
        d = por_q.setdefault(r["id"], dict(id=r["id"], origem=r["origem"], simulado=r["simulado"], edital=r["edital"],
                                          inicio=" ".join((r["inicio"] or "").split()), gabarito=r["gabarito"],
                                          tentativas=0, acertos=0, ultima=None))
        d["tentativas"] += 1
        d["acertos"] += r["acerto"]
        if d["ultima"] is None:
            d["ultima"] = dict(resposta=r["resposta"], acerto=r["acerto"], origem=r["r_origem"], data=r["data"],
                               simulado=r["simulado"], tempo_s=r["tempo_s"])
    return list(por_q.values())


def questao(con, qid):
    q = con.execute("""SELECT q.*, e.titulo AS edital_titulo FROM questao q LEFT JOIN edital e ON e.id = q.edital
                       WHERE q.id = ?""", (qid,)).fetchone()
    if not q:
        return None
    from .questoes import separar_alternativas, gabarito, fluir
    d = dict(q)
    d["enunciado"], d["alternativas"] = separar_alternativas(d["texto"])
    p = con.execute("SELECT dados FROM pratica_questao WHERE id = ?", (qid,)).fetchone()
    if p:
        x = json.loads(p[0])
        d["enunciado"] = x["enunciado"]
        d["alternativas"] = {k.upper(): v for k, v in sorted(x["alternativas"].items())}
    d.update(gabarito(con, qid))
    if d.get("comentario"):
        d["comentario"] = fluir(d["comentario"])
        ref = " ".join((d.get("referencia") or "").split())
        if ref and ref in " ".join(d["comentario"].split()):  # no curso a referência costuma repetir o comentário
            d["referencia"] = None
    d["respostas"] = [dict(r) for r in con.execute(
        "SELECT origem, data, ordem, resposta, acerto, tempo_s, status_revisao, nota, obs FROM resposta "
        "WHERE questao = ? ORDER BY COALESCE(ordem, 100000), data", (qid,))]
    d["obra_nome"] = obra_nome(d["obra"])
    from . import dificuldade
    d.update(dificuldade.da_questao(con, qid))
    d["invalida"] = bool(con.execute("SELECT 1 FROM questao_invalida WHERE questao = ?", (qid,)).fetchone())
    d["feedback"] = [dict(r) for r in con.execute(
        "SELECT texto, criado_em, processado_em, acao FROM questao_feedback WHERE questao = ? ORDER BY id", (qid,))]
    return d


def mapa_calor_sql(con, fonte="todas", ultimos=24):
    sims = [r[0] for r in con.execute(
        "SELECT DISTINCT q.simulado FROM questao q WHERE q.origem = 'SP' ORDER BY q.simulado DESC LIMIT ?", (ultimos,))][::-1]
    if not sims:
        return {"simulados": [], "linhas": []}
    ph = ",".join("?" * len(sims))
    linhas = []
    for mid, tit in con.execute("SELECT id, titulo FROM edital WHERE nivel = 0 ORDER BY ordem"):
        vals = dict((s, (n, a)) for s, n, a in con.execute(
            f"""SELECT q.simulado, COUNT(*), AVG(r.acerto) FROM resposta r JOIN questao q ON q.id = r.questao
                WHERE r.origem = 'planilha' AND (q.edital = ? OR q.edital LIKE ?) AND q.simulado IN ({ph}){VALIDA}
                GROUP BY q.simulado""", (mid, mid + ".%", *sims)))
        linhas.append({"no": "e:" + mid, "rotulo": f"{mid} · {tit}",
                       "valores": [{"simulado": s, "n": vals.get(s, (0, None))[0], "acerto": vals.get(s, (0, None))[1]}
                                   for s in sims]})
    return {"simulados": sims, "linhas": linhas}


# ------------------------------------------------------------------ índice em memória (drill-down rápido)
# As respostas cabem folgadas na memória (~10 mil linhas). Carregamos uma vez e recalculamos tudo em Python;
# o índice é refeito sozinho quando o banco muda (nova resposta, contestação, questão nova).
import threading
from collections import defaultdict

_IDX = {"versao": None, "base": None}
_TRAVA = threading.Lock()


def _versao(con):
    return con.execute("""SELECT (SELECT COUNT(*) || '-' || COALESCE(MAX(id), 0) FROM resposta),
                                 (SELECT COUNT(*) FROM questao_invalida), (SELECT COUNT(*) FROM questao),
                                 (SELECT COUNT(*) FROM edital),
                                 (SELECT valor FROM parametro WHERE chave = 'peso_meia_vida_simulados')""").fetchone()


class _Base:
    def __init__(self, con):
        cols = ("acerto", "r_origem", "ordem", "data", "resposta", "tempo_s", "id", "origem", "obra", "secao",
                "edital", "simulado", "gabarito", "inicio")
        self.linhas = [dict(zip(cols, r)) for r in con.execute(f"""
            SELECT r.acerto, r.origem, r.ordem, r.data, r.resposta, r.tempo_s, q.id, q.origem, q.obra,
                   COALESCE(q.secao, ''), COALESCE(q.edital, ''), q.simulado, q.gabarito, substr(q.texto, 1, 140)
            FROM resposta r JOIN questao q ON q.id = r.questao
            WHERE r.acerto IS NOT NULL{VALIDA}{DE_SIMULADO}""")]
        self.linhas.sort(key=lambda r: (r["ordem"] if r["ordem"] is not None else 100000, r["data"] or ""))
        # questões SP com peso de recência: a fatia da prova acompanha os simulados mais novos (matéria nova)
        mv = float(config.obter(con, "peso_meia_vida_simulados") or 0)
        sp = con.execute("SELECT obra, COALESCE(secao, ''), COALESCE(edital, ''), simulado FROM questao "
                         "WHERE origem = 'SP'").fetchall()
        ult = max((r[3] for r in sp if r[3] is not None), default=0)
        self.sp = [(o, s, e, 0.5 ** ((ult - (sim if sim is not None else ult)) / mv) if mv > 0 else 1.0)
                   for o, s, e, sim in sp]
        self.edital = {r[0]: dict(titulo=r[1], pai=r[2], nivel=r[3], ordem=r[4]) for r in con.execute(
            "SELECT id, titulo, pai, nivel, ordem FROM edital")}
        self.filhos_edital = defaultdict(list)
        for k, e in sorted(self.edital.items(), key=lambda x: (x[1]["ordem"] is None, x[1]["ordem"])):
            self.filhos_edital[e["pai"] or ""].append(k)

    def rotulo(self, no):
        if no == "geral":
            return "Geral"
        tipo, chave = no.split(":", 1)
        if tipo == "e":
            e = self.edital.get(chave)
            return f"{chave} · {e['titulo']}" if e else chave
        if tipo == "o":
            return obra_nome(chave)
        obra, sec = chave.split("|", 1)
        return f"{obra} · {sec or 'sem capítulo'}"

    def caminho(self, no):
        out = [no]
        if no.startswith("e:"):
            k = no[2:]
            while (self.edital.get(k) or {}).get("pai"):
                k = self.edital[k]["pai"]
                out.insert(0, "e:" + k)
        elif no.startswith("c:"):
            out.insert(0, "o:" + no[2:].split("|", 1)[0])
        if no != "geral":
            out.insert(0, "geral")
        return [{"no": n, "rotulo": self.rotulo(n)} for n in out]


def _base(con):
    v = _versao(con)
    with _TRAVA:
        if _IDX["versao"] != v:
            _IDX["base"], _IDX["versao"] = _Base(con), v
        return _IDX["base"]


def _casa(no):
    """Função (obra, secao, edital) -> bool para o nó."""
    if no == "geral":
        return lambda o, s, e: True
    tipo, chave = no.split(":", 1)
    if tipo == "e":
        pre = chave + "."
        return lambda o, s, e: e == chave or e.startswith(pre)
    if tipo == "o":
        return lambda o, s, e: o == chave
    obra, sec = chave.split("|", 1)
    return lambda o, s, e: o == obra and s == sec


_ORIGEM = {"todas": None, "curso": "SP", "ia": "IA"}


def _estat(seq, n_sp, tot_sp):
    """seq: acertos (0..1) na ordem cronológica."""
    ult = seq[-15:]
    return {"n": len(seq), "acertos": sum(seq), "acerto": (sum(seq) / len(seq)) if seq else None,
            "ultimas15": (sum(ult) / len(ult)) if ult else None, "peso": n_sp / tot_sp,
            "spark": [round(sum(seq[max(0, i - 9):i + 1]) / len(seq[max(0, i - 9):i + 1]), 3)
                      for i in range(max(0, len(seq) - 40), len(seq), 3)]}


def _serie(linhas):
    sim, web = defaultdict(lambda: [0, 0.0]), defaultdict(lambda: [0, 0.0])
    for r in linhas:
        if r["r_origem"] == "planilha":
            g = sim[r["simulado"]]
        elif r["r_origem"] == "web":
            g = web[(r["data"] or "")[:10]]
        else:
            continue
        g[0] += 1
        g[1] += r["acerto"]
    return ([{"x": f"S{k}", "n": n, "acerto": a / n} for k, (n, a) in sorted(sim.items(), key=lambda x: (x[0] is None, x[0]))]
            + [{"x": k, "n": n, "acerto": a / n} for k, (n, a) in sorted(web.items())])


def _questoes(linhas):
    por_q = {}
    for r in reversed(linhas):  # mais recente primeiro
        d = por_q.setdefault(r["id"], dict(id=r["id"], origem=r["origem"], simulado=r["simulado"], edital=r["edital"],
                                           inicio=" ".join((r["inicio"] or "").split()), gabarito=r["gabarito"],
                                           tentativas=0, acertos=0, ultima=None))
        d["tentativas"] += 1
        d["acertos"] += r["acerto"]
        if d["ultima"] is None:
            d["ultima"] = dict(resposta=r["resposta"], acerto=r["acerto"], origem=r["r_origem"], data=r["data"],
                               simulado=r["simulado"], tempo_s=r["tempo_s"])
    return list(por_q.values())


def no(con, no_, fonte="todas", pai=None, modo="edital"):
    b = _base(con)
    if no_ != "geral" and no_.split(":", 1)[0] not in ("e", "o", "c"):
        raise ValueError(no_)
    casa, orig = _casa(no_), _ORIGEM[fonte]
    linhas = [r for r in b.linhas if (orig is None or r["origem"] == orig) and casa(r["obra"], r["secao"], r["edital"])]
    tot_sp = sum(w for *_, w in b.sp) or 1
    n_sp = lambda c: sum(w for o, s, e, w in b.sp if c(o, s, e))
    res = {"no": no_, "rotulo": b.rotulo(no_), "caminho": b.caminho(no_),
           **_estat([r["acerto"] for r in linhas], n_sp(casa), tot_sp), "serie": _serie(linhas)}
    if pai and pai.startswith("e:") and no_.startswith("c:"):
        res["caminho"] = b.caminho(pai) + [{"no": no_, "rotulo": res["rotulo"]}]
    if modo == "bib":
        res["caminho"][0]["rotulo"] = "Bibliografia"
        if no_ == "geral":
            res["rotulo"] = "Bibliografia"
    if no_.startswith("c:"):
        res["questoes"] = _questoes(linhas)
        return res
    if modo == "bib" and (no_ == "geral" or no_.startswith("o:")):
        # bibliografia: obras (ou capítulos da obra) da mais cobrada para a menos cobrada nos simulados do curso
        tipo = "obra" if no_ == "geral" else "capitulo"
        grupos = defaultdict(list)
        for r in linhas:
            grupos[f"o:{r['obra']}" if tipo == "obra" else f"c:{r['obra']}|{r['secao']}"].append(r["acerto"])
        fs = [{"no": f, "rotulo": b.rotulo(f), **_estat(g, n_sp(_casa(f)), tot_sp)} for f, g in grupos.items() if f != "o:None"]
        fs.sort(key=lambda f: (-(f["peso"] or 0), -f["n"]))
        res["tipo_filhos"], res["filhos"] = tipo, fs
        return res
    # filhos: uma passada pelas linhas do nó, distribuindo cada resposta no filho certo
    if no_ == "geral":
        tipo, filhos = "materia", ["e:" + k for k in b.filhos_edital[""] if b.edital[k]["nivel"] == 0]
    elif no_.startswith("e:"):
        tipo, filhos = "item", ["e:" + k for k in b.filhos_edital[no_[2:]]]
    else:
        tipo, filhos = "capitulo", []
    def chave_filho(r):
        if tipo == "capitulo":
            return f"c:{r['obra']}|{r['secao']}"
        for f in filhos:
            k = f[2:]
            if r["edital"] == k or r["edital"].startswith(k + "."):
                return f
        return None
    grupos = defaultdict(list)
    for r in linhas:
        k = chave_filho(r)
        if k:
            grupos[k].append(r["acerto"])
    if tipo == "item" and not grupos:  # item sem subitens com respostas: desce direto para os capítulos
        tipo = "capitulo"
        for r in linhas:
            grupos[chave_filho(r)].append(r["acerto"])
    if tipo == "capitulo":
        filhos = sorted(grupos, key=lambda c: -len(grupos[c])) if no_.startswith("e:") else sorted(grupos, key=_ordem_cap)
    res["tipo_filhos"] = tipo
    res["filhos"] = [{"no": f, "rotulo": b.rotulo(f), **_estat(grupos[f], n_sp(_casa(f)), tot_sp)}
                     for f in filhos if grupos.get(f)]
    return res


def mapa_calor(con, fonte="todas", ultimos=24):
    b = _base(con)
    sims = sorted({r["simulado"] for r in b.linhas if r["origem"] == "SP" and r["simulado"] is not None})[-ultimos:]
    if not sims:
        return {"simulados": [], "linhas": []}
    orig, conj = _ORIGEM[fonte], set(sims)
    linhas = []
    for mid in b.filhos_edital[""]:
        if b.edital[mid]["nivel"] != 0:
            continue
        g = defaultdict(lambda: [0, 0.0])
        for r in b.linhas:
            if r["r_origem"] == "planilha" and r["simulado"] in conj and (orig is None or r["origem"] == orig) \
                    and (r["edital"] == mid or r["edital"].startswith(mid + ".")):
                g[r["simulado"]][0] += 1
                g[r["simulado"]][1] += r["acerto"]
        linhas.append({"no": "e:" + mid, "rotulo": b.rotulo("e:" + mid),
                       "valores": [{"simulado": s, "n": g[s][0], "acerto": (g[s][1] / g[s][0]) if g[s][0] else None}
                                   for s in sims]})
    return {"simulados": sims, "linhas": linhas}
