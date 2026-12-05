r"""Eficácia dos giros (revisões espaçadas): o giro melhora o acerto além do que a dificuldade e a evolução geral explicam?

Entradas (locais):
  desempenho/curso/dificuldade.json      b de cada questão (scripts/dificuldade.py)
  desempenho/curso/datas_simulados.csv   simulado, inicio, fim: quando o candidato enviou o cartão-resposta (site do curso)
  desempenho/desempenho.sqlite           respostas (origem='planilha'), giro_topico (nº de giros e data do último),
                                         giro_escala (intervalo planejado de cada giro), giro_evento (giros da plataforma)

Datas dos giros: a planilha guarda só o nº de giros e a data do último. As datas anteriores são reconstruídas para
trás pela escala planejada (giro k ocorre escala[k] dias antes do giro k+1). É uma estimativa: vale se o cronograma
foi seguido. Giros de `giro_evento` (plataforma), quando houver, entram com a data real.

Modelo (logístico, efeitos fixos com penalização ridge):
  logit P(acerto) = −b_q + α_simulado + γ_tópico + Σ β_faixa·[nº de giros antes da prova na faixa] + β_r·recência
  α_simulado absorve a evolução geral (cansaço, fase, nível do simulado); γ_tópico absorve a facilidade do tópico
  para você. β mede o ganho *dentro do mesmo tópico* quando ele acumulou giros, comparado com outros tópicos na mesma
  prova. Recência = log2(1 + dias desde o giro mais recente do tópico antes da prova), só quando já houve giro.
  Por tópico: resíduo médio (acerto − previsto sem efeito de giro) antes e depois do 1º giro, encolhido.

Uso:  .venv\Scripts\python.exe scripts\eficacia_giro.py
Saídas: desempenho/curso/eficacia_giro.json e docs/analises/eficacia_giro.md
"""
import collections, csv, json, math, sqlite3, sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
DB = RAIZ / "desempenho" / "desempenho.sqlite"
CURSO = RAIZ / "desempenho" / "curso"
SAIDA_JSON = CURSO / "eficacia_giro.json"
SAIDA_MD = RAIZ / "docs" / "analises" / "eficacia_giro.md"
FAIXAS = [(1, 4), (5, 8), (9, 12), (13, 99)]      # nº de giros acumulados antes da prova (0 = referência)
LAMBDA_FE = 1.0       # penalização ridge dos efeitos de simulado e tópico (priori N(0, 1))
LAMBDA_B = 0.01       # quase sem penalização nos efeitos de giro
K_TOPICO = 10.0       # encolhimento do resíduo por tópico (pseudo-questões)
MIN_TOPICO = 8        # questões antes e depois para o tópico entrar na lista


def sig(x):
    return 1 / (1 + np.exp(-x))


def ler():
    dif = json.loads((CURSO / "dificuldade.json").read_text(encoding="utf-8"))
    b = {q: v["b"] for q, v in dif["questoes"].items()}
    datas = {}
    with open(CURSO / "datas_simulados.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["fim"] or r["inicio"]:
                datas[int(r["simulado"])] = date.fromisoformat((r["fim"] or r["inicio"])[:10])
    con = sqlite3.connect(DB)
    q = {r[0]: (r[1], r[2] or "", r[3]) for r in con.execute(
        "SELECT id, obra, secao, simulado FROM questao WHERE origem='SP'")}
    resp = [(qid, float(a)) for qid, a in con.execute(
        "SELECT questao, acerto FROM resposta WHERE origem='planilha' AND acerto IS NOT NULL")]
    escala = dict(con.execute("SELECT giro, dias FROM giro_escala"))
    tops = [dict(zip(("id", "titulo", "obra", "capitulo", "giro", "ultimo", "tipo"), r)) for r in con.execute(
        "SELECT id, titulo, obra, capitulo, giro, ultimo, tipo FROM giro_topico WHERE elegivel = 1")]
    ev = collections.defaultdict(list)
    for t, d in con.execute("SELECT topico, data FROM giro_evento"):
        ev[t].append(date.fromisoformat(d[:10]))
    con.close()
    return b, datas, q, resp, escala, tops, ev


def datas_giros(t, escala, ev):
    """Datas estimadas de todos os giros do tópico (planilha reconstruída pela escala + plataforma)."""
    n, ult = t["giro"] or 0, t["ultimo"]
    out = []
    if n and ult:
        d = date.fromisoformat(str(ult)[:10])
        out.append(d)
        for k in range(n - 1, 0, -1):          # giro k aconteceu escala[k] dias antes do giro k+1
            d = d - timedelta(days=escala.get(k, 90))
            out.append(d)
    out += [d for d in ev.get(t["id"], []) if not ult or d > date.fromisoformat(str(ult)[:10])]
    return sorted(out)


def mapear(tops, q):
    """Tópicos de giro de cada chave (obra, secao), como em pscpp/agenda.py: capítulo exato; senão a obra inteira,
    exceto capítulos que já têm tópico próprio."""
    por_cap = collections.defaultdict(list)
    por_obra = collections.defaultdict(list)
    for t in tops:
        (por_cap[(t["obra"], t["capitulo"])] if t["capitulo"] else por_obra[t["obra"]]).append(t)
    m = {}
    for obra, secao, _ in set(q.values()):
        m[(obra, secao)] = por_cap.get((obra, secao)) or por_obra.get(obra, [])
    return m


def ajustar(X, off, y, pen):
    """Logística com penalização ridge diagonal (Newton). Retorna coeficientes e erros-padrão (Laplace)."""
    w = np.zeros(X.shape[1])
    P = np.diag(pen)
    for _ in range(50):
        p = sig(off + X @ w)
        g = X.T @ (y - p) - P @ w
        H = (X * (p * (1 - p))[:, None]).T @ X + P
        step = np.linalg.solve(H, g)
        w += step
        if np.max(np.abs(step)) < 1e-7:
            break
    ep = np.sqrt(np.diag(np.linalg.inv(H)))
    return w, ep


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    b, datas, q, resp, escala, tops, ev = ler()
    gd = {t["id"]: datas_giros(t, escala, ev) for t in tops}
    mapa = mapear(tops, q)
    linhas = []
    for qid, y in resp:
        if qid not in b or qid not in q:
            continue
        obra, secao, sim = q[qid]
        if sim not in datas:
            continue
        d = datas[sim]
        ts = mapa.get((obra, secao), [])
        if not ts:
            continue
        antes = [[x for x in gd[t["id"]] if x < d] for t in ts]
        G = float(np.mean([len(a) for a in antes]))
        ult = max((a[-1] for a in antes if a), default=None)
        rec = math.log2(1 + (d - ult).days) if ult else 0.0
        chave = f"{obra}|{secao}" if any(t["capitulo"] for t in ts) else obra
        linhas.append(dict(q=qid, y=y, b=b[qid], sim=sim, data=d, G=G, rec=rec, tem=1.0 if ult else 0.0,
                           chave=chave, tipo=ts[0]["tipo"] or "?"))
    if len(linhas) < 200:
        sys.exit(f"Poucas respostas com data e tópico de giro ({len(linhas)}).")

    # só faixas com dados entram no modelo
    faixas = [(lo, hi) for lo, hi in FAIXAS if any(lo <= l["G"] <= hi + 0.999 for l in linhas)]
    sims = sorted({l["sim"] for l in linhas}); chaves = sorted({l["chave"] for l in linhas})
    isim = {s: i for i, s in enumerate(sims)}; ich = {c: i for i, c in enumerate(chaves)}
    nf = len(faixas)
    n, p = len(linhas), len(sims) + len(chaves) + nf + 2
    X = np.zeros((n, p)); y = np.array([l["y"] for l in linhas]); off = -np.array([l["b"] for l in linhas])
    for i, l in enumerate(linhas):
        X[i, isim[l["sim"]]] = 1
        X[i, len(sims) + ich[l["chave"]]] = 1
        for j, (lo, hi) in enumerate(faixas):
            if lo <= l["G"] <= hi + 0.999:
                X[i, len(sims) + len(chaves) + j] = 1
        X[i, -2] = l["rec"]          # recência (0 quando ainda não houve giro)
        X[i, -1] = l["tem"]          # houve giro (separa "sem giro" de "giro hoje")
    pen = np.r_[np.full(len(sims) + len(chaves), LAMBDA_FE), np.full(nf + 2, LAMBDA_B)]
    w, ep = ajustar(X, off, y, pen)
    o = len(sims) + len(chaves)
    efeitos = []
    for j, (lo, hi) in enumerate(faixas):
        k = X[:, o + j] > 0
        # efeito em p.p. para a questão típica: média de σ(η) − σ(η − β) nas respostas da faixa
        eta = off[k] + X[k] @ w
        pp = float(np.mean(sig(eta) - sig(eta - w[o + j]))) * 100
        efeitos.append({"faixa": f"{lo}–{hi}" if hi < 99 else f"{lo}+", "n": int(k.sum()),
                        "beta": round(float(w[o + j]), 3), "ep": round(float(ep[o + j]), 3), "pp": round(pp, 1)})
    rec = {"beta": round(float(w[-2]), 3), "ep": round(float(ep[-2]), 3),
           "nota": "por dobra de dias desde o último giro (log2)"}

    # resíduo por tópico, antes e depois do 1º giro, sem os efeitos de giro e de tópico
    base = off + X[:, :len(sims)] @ w[:len(sims)]
    calib = np.log(np.mean(y) / (1 - np.mean(y))) - np.log(np.mean(sig(base)) / (1 - np.mean(sig(base))))
    prev = sig(base + calib)
    res = collections.defaultdict(lambda: {"antes": [], "depois": []})
    for i, l in enumerate(linhas):
        res[l["chave"]]["depois" if l["tem"] else "antes"].append(y[i] - prev[i])
    topicos = {}
    for c, r in res.items():
        a, d = r["antes"], r["depois"]
        if len(a) < MIN_TOPICO or len(d) < MIN_TOPICO:
            continue
        ma, md = sum(a) / (len(a) + K_TOPICO), sum(d) / (len(d) + K_TOPICO)
        giros = max(l["G"] for l in linhas if l["chave"] == c)
        topicos[c] = {"n_antes": len(a), "n_depois": len(d), "residuo_antes": round(ma, 4),
                      "residuo_depois": round(md, 4), "mudanca": round(md - ma, 4), "giros_ate_ultima_prova": giros}

    # habilidade relativa à turma por simulado (todas as questões com b, não só as ligadas a giro)
    primeiros = sorted(datas_giros(t, escala, ev)[0] for t in tops if t["giro"])
    inicio = primeiros[len(primeiros) // 10] if primeiros else None   # data em que 10% dos tópicos já tinham giro
    por_sim = collections.defaultdict(lambda: ([], []))
    for qid, yy in resp:
        if qid in b and qid in q and q[qid][2] in datas:
            por_sim[q[qid][2]][0].append(yy); por_sim[q[qid][2]][1].append(b[qid])
    serie = []
    for sim in sorted(por_sim):
        yy, bb = np.array(por_sim[sim][0]), np.array(por_sim[sim][1])
        th = 0.0
        for _ in range(50):
            pp_ = sig(th - bb); h = np.sum(pp_ * (1 - pp_)); th += (np.sum(yy - pp_) - th / 25) / (h + 1 / 25)
        serie.append({"simulado": sim, "data": datas[sim].isoformat(), "n": len(yy), "theta": round(th, 3),
                      "ep": round(1 / math.sqrt(h), 3), "acerto": round(float(yy.mean()), 4),
                      "depois": int(bool(inicio and datas[sim] >= inicio))})
    # θ_s = a + c·anos + d·[depois do início dos giros], ponderado por 1/ep²
    A = np.array([[1, (date.fromisoformat(r["data"]) - date(2022, 1, 1)).days / 365.25, r["depois"]] for r in serie])
    t_ = np.array([r["theta"] for r in serie]); W = np.array([1 / r["ep"] ** 2 for r in serie])
    its = None
    if A[:, 2].sum() >= 3:
        M = (A * W[:, None]).T @ A
        coef = np.linalg.solve(M, (A * W[:, None]).T @ t_)
        resid = t_ - A @ coef
        disp = max(1.0, float(np.sum(W * resid ** 2) / (len(t_) - 3)))   # superdispersão entre simulados
        epc = np.sqrt(np.diag(np.linalg.inv(M)) * disp)
        its = {"inicio_giros": inicio.isoformat(), "simulados_depois": int(A[:, 2].sum()),
               "tendencia_ano": round(float(coef[1]), 3), "tendencia_ep": round(float(epc[1]), 3),
               "salto": round(float(coef[2]), 3), "salto_ep": round(float(epc[2]), 3),
               "salto_pp": round(float(np.mean(sig(1.1 + coef[2] - np.array(list(b.values())))
                                         - sig(1.1 - np.array(list(b.values()))))) * 100, 1)}

    # resíduo (acerto − previsto pela θ global e b) por período × tipo de matéria (tipo do tópico de giro da obra)
    dif = json.loads((CURSO / "dificuldade.json").read_text(encoding="utf-8"))
    th_g = dif["meta"]["theta"]
    tipos = collections.defaultdict(collections.Counter)
    for t in tops:
        if t["obra"]:
            tipos[t["obra"]][t["tipo"] or "?"] += 1
    tipo_obra = {o: c.most_common(1)[0][0] for o, c in tipos.items()}
    corte1 = date(2025, 7, 1)
    def periodo(d):
        return "1: até jun/2025" if d < corte1 else ("2: jul/2025 ao início dos giros" if not inicio or d < inicio
                                                     else "3: depois do início dos giros")
    dec = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for qid, yy in resp:
        if qid in b and qid in q and q[qid][2] in datas:
            g = dec[(periodo(datas[q[qid][2]]), tipo_obra.get(q[qid][0], "sem tópico"))]
            g[0] += 1; g[1] += yy; g[2] += float(sig(th_g - b[qid]))
    por_periodo = collections.Counter()
    for (per, _), v in dec.items():
        por_periodo[per] += v[0]
    decomp = [{"periodo": per, "tipo": tp, "n": v[0], "fracao_do_periodo": round(v[0] / por_periodo[per], 3),
               "acerto": round(v[1] / v[0], 4), "previsto": round(v[2] / v[0], 4),
               "residuo": round((v[1] - v[2]) / v[0], 4)} for (per, tp), v in sorted(dec.items())]

    meta = {"gerado_em": date.today().isoformat(), "respostas": n, "simulados": [sims[0], sims[-1], len(sims)],
            "topicos_chave": len(chaves), "periodo": [min(l["data"] for l in linhas).isoformat(),
                                                      max(l["data"] for l in linhas).isoformat()],
            "respostas_com_giro_previo": int(sum(l["tem"] for l in linhas)),
            "datas_giro": "reconstruídas pela escala a partir do último giro da planilha",
            "giro_evento": sum(len(v) for v in ev.values())}
    out = {"meta": meta, "efeito_giros": efeitos, "recencia": rec, "serie": serie, "antes_depois": its,
           "decomposicao": decomp,
           "topicos": topicos}
    SAIDA_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    relatorio(out)
    print(json.dumps({"efeito_giros": efeitos, "recencia": rec, "antes_depois": its}, ensure_ascii=False))


def relatorio(out):
    m, E, R, T = out["meta"], out["efeito_giros"], out["recencia"], out["topicos"]
    ordem = sorted(T.items(), key=lambda kv: kv[1]["mudanca"])
    D = {(d["periodo"][0], d["tipo"]): d for d in out["decomposicao"]}
    nova3, nova1 = D.get(("3", "Matéria Nova")), D.get(("1", "Matéria Nova"))
    ic = [(e["faixa"], e["pp"], e["beta"] - 1.96 * e["ep"], e["beta"] + 1.96 * e["ep"]) for e in E]
    inconclusivo = all(lo < 0 < hi for _, _, lo, hi in ic)
    # ep ∝ 1/√n: respostas pós-giro necessárias para o ep médio das faixas cair a 0,25
    ep_med = float(np.mean([e["ep"] for e in E]))
    necessarias = int(round(m["respostas_com_giro_previo"] * (ep_med / 0.25) ** 2, -2))
    L = ["# Eficácia dos giros", "",
         f"Gerado por `scripts/eficacia_giro.py` em {m['gerado_em']}. Números completos em "
         "`desempenho/curso/eficacia_giro.json`.", "",
         "## Conclusão",
         *([f"- Matéria nova passou de {nova1['fracao_do_periodo']:.0%} para {nova3['fracao_do_periodo']:.0%} das "
            f"questões, e nela você está {nova3['residuo']*100:+.1f} p.p. em relação ao previsto (antes: "
            f"{nova1['residuo']*100:+.1f}). É a principal causa da queda recente em relação à turma."]
           if nova1 and nova3 else []),
         ("- Efeito dos giros por tópico: inconclusivo (todos os intervalos de 95% incluem zero; "
          f"{m['respostas_com_giro_previo']} respostas depois de giro)." if inconclusivo else
          "- Efeito dos giros por tópico: ver tabela (algum intervalo de 95% exclui zero)."),
         "- Para medir a qualidade de cada revisão: registrar cada giro com data (e recall/avaliação) e a data de cada "
         f"resposta. Para erro de ±0,25 em β (≈ ±5 p.p.) são precisas ≈ {necessarias} respostas depois de giro "
         f"(hoje {m['respostas_com_giro_previo']}).", "",
         "## Dados",
         f"- {m['respostas']} respostas de {m['simulados'][2]} simulados ({m['simulados'][0]}–{m['simulados'][1]}), "
         f"{m['periodo'][0]} a {m['periodo'][1]}, ligadas a {m['topicos_chave']} chaves de tópico de giro.",
         f"- {m['respostas_com_giro_previo']} respostas vieram depois de pelo menos um giro do tópico.",
         "- Data da prova = envio do cartão-resposta no site. Datas dos giros reconstruídas pela escala a partir do "
         "último giro da planilha (não há histórico).", "",
         "## Sua posição em relação à turma ao longo do tempo",
         *( [f"- Tendência: {out['antes_depois']['tendencia_ano']:+.2f} ± {out['antes_depois']['tendencia_ep']:.2f} "
             f"de θ por ano; depois do início dos giros ({out['antes_depois']['inicio_giros']}, "
             f"{out['antes_depois']['simulados_depois']} simulados): salto de {out['antes_depois']['salto']:+.2f} ± "
             f"{out['antes_depois']['salto_ep']:.2f} (≈ {out['antes_depois']['salto_pp']:+.1f} p.p.)."]
            if out["antes_depois"] else []),
         "- Acerto real − previsto (dificuldade da turma e sua θ global), por período e tipo de matéria:", "",
         "| Período | Tipo | n | % do período | Você | Previsto | Resíduo |", "|---|---|---|---|---|---|---|",
         *[f"| {d['periodo']} | {d['tipo']} | {d['n']} | {d['fracao_do_periodo']:.0%} | {d['acerto']:.0%} | "
           f"{d['previsto']:.0%} | {d['residuo']*100:+.1f} |" for d in out["decomposicao"] if d["n"] >= 30],
         "",
         "## Efeito do nº de giros acumulados",
         "Comparado com o mesmo tópico sem giro, na mesma prova e com a mesma dificuldade.", "",
         "| Giros antes da prova | Respostas | Efeito (p.p.) | β ± ep |", "|---|---|---|---|"]
    for e in E:
        L.append(f"| {e['faixa']} | {e['n']} | {e['pp']:+.1f} | {e['beta']:+.2f} ± {e['ep']:.2f} |")
    L += ["", f"Recência: β = {R['beta']:+.2f} ± {R['ep']:.2f} {R['nota']} (negativo = esquece com o tempo).", "",
          "## Tópicos: resíduo antes × depois do 1º giro",
          "Resíduo = acerto − previsto (dificuldade + momento); encolhido. Mudança negativa = giro não está "
          "rendendo.", "",
          f"Só tópicos com ≥{MIN_TOPICO} questões antes e depois.", "",
          "| Tópico | n antes/depois | Antes | Depois | Mudança |", "|---|---|---|---|---|"]
    for c, v in ordem:
        L.append(f"| {c} | {v['n_antes']}/{v['n_depois']} | {v['residuo_antes']*100:+.0f} | "
                 f"{v['residuo_depois']*100:+.0f} | {v['mudanca']*100:+.0f} |")
    L += ["", "## Ressalvas",
          "- Sem histórico de giros: as datas anteriores ao último são estimadas pela escala; atrasos e adiantamentos "
          "reais diluem o efeito.",
          "- Tópicos no nível da obra cobrem vários capítulos; o efeito por tópico é mais fraco ali.",
          "- Correlação, não experimento: você pode ter girado mais os tópicos em que já vinha melhorando.",
          "- Para medir de verdade daqui em diante: gravar cada giro em `giro_evento` e a data em `resposta.data`."]
    SAIDA_MD.parent.mkdir(parents=True, exist_ok=True)
    SAIDA_MD.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
