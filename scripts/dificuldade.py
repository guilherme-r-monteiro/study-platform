r"""Dificuldade real das questões (estatística da turma) × desempenho do candidato.

Entrada (local, fora do git):
  desempenho/curso/questoes_turma.csv   id, simulado, questao, p_turma, n_turma[, dist]
      p_turma = fração da turma que acertou (0–1); n_turma = nº de respostas (vazio se o site não informa);
      dist = JSON opcional com a distribuição por alternativa (só agregado).
  desempenho/curso/simulados_turma.csv  (opcional) simulado, media_turma, dp_turma, n_turma
      média e desvio-padrão da nota da turma (fração 0–1), para calibrar a dispersão de habilidade.
  desempenho/desempenho.sqlite          respostas do candidato (origem='planilha') e classificação das questões.

Modelo (Rasch / 1PL):
  P(acerto | θ, b) = σ(θ − b). Habilidade da turma ~ N(0, s²); então p_turma ≈ σ(−b / √(1 + π s²/8)),
  logo b = −logit(p̃)·√(1 + π s²/8), com p̃ = (acertos+½)/(n+1) quando n é conhecido.
  s é ajustado para reproduzir o desvio-padrão das notas da turma (se houver), senão s = S_PADRAO.
  θ do candidato: máxima verossimilhança com os b fixos. Por tópico, um desvio δ_t (θ+δ_t) com priori N(0, τ²)
  (aproximação de Laplace); τ estimado pelo método dos momentos entre os itens do edital.
  Ganho esperado do tópico = peso na prova × média_q[σ(θ−b) − σ(θ+δ_t−b)] × 100
  = pontos a cada 100 questões recuperados se o candidato acertasse o tópico no nível previsto pela sua habilidade.
  Monte Carlo: prova de N questões sorteadas por peso dos tópicos (frequência nos simulados 95–223), θ e δ_t
  sorteados das posteriores; "depois" = δ_t ≥ 0 nos top-N tópicos com lacuna.

Uso:  .venv\Scripts\python.exe scripts\dificuldade.py [--top 15] [--n-prova 70] [--sims 20000]
Saídas: desempenho/curso/dificuldade.json e docs/analises/dificuldade_turma.md
"""
import argparse, collections, csv, json, math, sqlite3, sys
from datetime import date
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
DB = RAIZ / "desempenho" / "desempenho.sqlite"
CURSO = RAIZ / "desempenho" / "curso"
SAIDA_JSON = CURSO / "dificuldade.json"
SAIDA_MD = RAIZ / "docs" / "analises" / "dificuldade_turma.md"
S_PADRAO = 1.0     # dispersão (logit) da habilidade da turma quando não há DP das notas
MIN_Q_TOPICO = 3   # questões com dado da turma para o tópico entrar no ranking


def sig(x):
    return 1.0 / (1.0 + np.exp(-x))


def logit(p):
    return math.log(p / (1 - p))


def fator(s):
    return math.sqrt(1 + math.pi * s * s / 8)


# ---------------------------------------------------------------- dados
FAIXAS = [(0, 50), (50, 60), (60, 70), (70, 80), (80, 90), (90, 100)]


def _phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def dp_faixas(cont, mu):
    """DP (fração) das notas da turma: normal de média mu (média do % de acerto das questões), ajustada por máxima
    verossimilhança às contagens por faixa. A faixa <50% mistura alunos fracos com quem abriu e abandonou o simulado
    (nota baixa por falta de resposta), então só entram as faixas ≥50%, com a normal truncada em 50%."""
    best = None
    for sd in np.arange(0.03, 0.30, 0.0025):
        ll = 0.0
        cauda = max(1 - _phi((0.5 - mu) / sd), 1e-12)
        for (lo, hi), k in list(zip(FAIXAS, cont))[1:]:
            a = _phi((lo / 100 - mu) / sd)
            z = 1.0 if hi == 100 else _phi((hi / 100 - mu) / sd)
            ll += k * math.log(max((z - a) / cauda, 1e-12))
        if best is None or ll > best[0]:
            best = (ll, float(sd))
    return best[1]


def importar_bruto():
    """bruto_comparativo.txt (coleta da aba "Desempenho Comparativo", 1 linha por ciclo) → CSVs.
    Linha: C|ciclo|participantes|encerramento|%turma|alunos|faixas(6 contagens)|num:acertos:erros:tempo_s[:A];...
    Ciclos migrados trazem cópias da mesma questão: as contagens já vêm somadas por número."""
    bruto = CURSO / "bruto_comparativo.txt"
    if not bruto.exists():
        return
    linhas = [l.strip() for l in bruto.read_text(encoding="utf-8").splitlines() if l.startswith("C|")]
    with open(CURSO / "questoes_turma.csv", "w", newline="", encoding="utf-8") as fq, \
         open(CURSO / "simulados_turma.csv", "w", newline="", encoding="utf-8") as fs:
        wq = csv.writer(fq)
        wq.writerow(["id", "simulado", "questao", "p_turma", "n_turma", "acertos", "erros", "tempo_medio_s", "anulada"])
        ws = csv.writer(fs)
        ws.writerow(["simulado", "media_turma", "dp_turma", "n_turma", "participantes", "encerramento",
                     "media_site", "faixas"])
        for l in linhas:
            _, sim, part, enc, media_site, alunos, faixas, qs = l.split("|")
            sim = int(sim)
            ps = []
            for item in qs.split(";"):
                f = item.split(":")
                num, ac, er, t = int(f[0]), int(f[1]), int(f[2]), int(f[3])
                anul = len(f) > 4 and f[4] == "A"
                n = ac + er
                p = "" if anul or n == 0 else round(ac / n, 5)
                if p != "" and num <= 70:
                    ps.append(p)
                wq.writerow([f"SP{sim:03d}-{num:02d}", sim, num, p, n or "", ac, er, t or "", int(anul)])
            cont = [int(x) for x in faixas.split(",")] if faixas else []
            media = float(np.mean(ps))
            sd = dp_faixas(cont, media) if sum(cont[1:]) >= 10 else ""
            ws.writerow([sim, round(media, 4), round(sd, 4) if sd != "" else "", alunos, part, enc,
                         float(media_site) / 100, faixas])


def ler_turma():
    importar_bruto()
    arq = CURSO / "questoes_turma.csv"
    if not arq.exists():
        sys.exit(f"Falta {arq.relative_to(RAIZ)} (coleta do site).")
    turma = {}
    with open(arq, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("p_turma") in (None, ""):
                continue
            p = float(r["p_turma"])
            p = p / 100 if p > 1 else p
            n = int(r["n_turma"]) if r.get("n_turma") else None
            turma[r["id"]] = {"simulado": int(r["simulado"]), "p_turma": p, "n_turma": n,
                              "dist": json.loads(r["dist"]) if r.get("dist") else None}
    notas = {}
    arq = CURSO / "simulados_turma.csv"
    if arq.exists():
        with open(arq, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                m = float(r["media_turma"]) if r.get("media_turma") else None
                d = float(r["dp_turma"]) if r.get("dp_turma") else None
                if m is not None and m > 1:
                    m /= 100
                if d is not None and d > 1:
                    d /= 100
                notas[int(r["simulado"])] = {"media": m, "dp": d,
                                             "n": int(r["n_turma"]) if r.get("n_turma") else None}
    return turma, notas


def ler_base():
    con = sqlite3.connect(DB)
    q = {r[0]: {"obra": r[1] or "?", "secao": r[2] or "", "edital": r[3] or "?", "simulado": r[4]}
         for r in con.execute("SELECT id, obra, secao, edital, simulado FROM questao WHERE origem='SP'")}
    resp = {}
    for qid, a in con.execute("SELECT questao, acerto FROM resposta WHERE origem='planilha' AND acerto IS NOT NULL"):
        resp[qid] = float(a)
    ed = {r[0]: {"titulo": r[1], "pai": r[2], "nivel": r[3], "caminho": r[4]}
          for r in con.execute("SELECT id, titulo, pai, nivel, caminho FROM edital")}
    con.close()
    return q, resp, ed


# ---------------------------------------------------------------- calibração
def p_suav(t):
    p, n = t["p_turma"], t["n_turma"]
    if n:
        return (p * n + 0.5) / (n + 1)
    return min(max(p, 0.01), 0.99)


def dificuldades(turma, s):
    f = fator(s)
    out = {}
    for qid, t in turma.items():
        p = p_suav(t)
        se = (f / math.sqrt(t["n_turma"] * p * (1 - p))) if t["n_turma"] else None
        out[qid] = (-logit(p) * f, se)
    return out


_GH_X, _GH_W = np.polynomial.hermite_e.hermegauss(41)
_GH_W = _GH_W / _GH_W.sum()


def dp_previsto(bs, s):
    """DP da fração de acertos de um aluno da turma (habilidade ~ N(0,s²)) numa prova com dificuldades bs."""
    th = _GH_X * s
    P = sig(th[:, None] - bs[None, :])          # nós × questões
    m = P.mean(1)
    var_entre = np.sum(_GH_W * m ** 2) - np.sum(_GH_W * m) ** 2
    var_dentro = np.sum(_GH_W * (P * (1 - P)).sum(1)) / len(bs) ** 2
    return math.sqrt(var_entre + var_dentro)


def ajustar_s(turma, notas):
    alvos = [(sim, v["dp"]) for sim, v in notas.items() if v.get("dp")]
    if not alvos:
        return S_PADRAO, "padrão (site sem DP das notas)"
    s = S_PADRAO
    for _ in range(20):          # ponto fixo: b depende de s, s depende de b
        b = dificuldades(turma, s)
        ss = []
        for sim, dp in alvos:
            bs = np.array([b[q][0] for q, t in turma.items() if t["simulado"] == sim])
            if len(bs) < 10:
                continue
            lo, hi = 0.05, 5.0
            for _ in range(50):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if dp_previsto(bs, mid) < dp else (lo, mid)
            ss.append((lo + hi) / 2)
        if not ss:
            return S_PADRAO, "padrão (poucas questões por simulado)"
        novo = float(np.median(ss))
        if abs(novo - s) < 1e-4:
            break
        s = novo
    return s, f"ajustado ao DP das notas de {len(ss)} simulados"


def theta_mv(y, b):
    th = 0.0
    for _ in range(50):
        p = sig(th - b)
        g, h = np.sum(y - p), np.sum(p * (1 - p))
        th += g / h
        if abs(g / h) < 1e-8:
            break
    return th, 1 / math.sqrt(np.sum(sig(th - b) * (1 - sig(th - b))))


def delta_laplace(y, b, th, tau):
    d = 0.0
    for _ in range(50):
        p = sig(th + d - b)
        g = np.sum(y - p) - d / tau ** 2
        h = np.sum(p * (1 - p)) + 1 / tau ** 2
        d += g / h
        if abs(g / h) < 1e-8:
            break
    return d, 1 / math.sqrt(h)


def estimar_tau(grupos, th):
    """Método dos momentos: var(δ bruto) − média da variância amostral."""
    est, var = [], []
    for y, b in grupos:
        p = sig(th - b)
        info = np.sum(p * (1 - p))
        if len(y) < MIN_Q_TOPICO or info < 0.5:
            continue
        est.append(np.sum(y - p) / info)
        var.append(1 / info)
    if len(est) < 5:
        return 0.5
    t2 = np.var(est) - np.mean(var)
    return float(min(max(math.sqrt(max(t2, 0)), 0.2), 1.5))


# ---------------------------------------------------------------- análise
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--n-prova", type=int, default=70)
    ap.add_argument("--sims", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=2027)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    turma, notas = ler_turma()
    qinfo, resp, ed = ler_base()
    turma = {k: v for k, v in turma.items() if k in qinfo}
    s, s_fonte = ajustar_s(turma, notas)
    b = dificuldades(turma, s)
    comuns = [q for q in turma if q in resp]
    if len(comuns) < 30:
        sys.exit(f"Só {len(comuns)} questões com dado da turma e resposta do candidato.")
    y_all = np.array([resp[q] for q in comuns])
    b_all = np.array([b[q][0] for q in comuns])
    th, th_se = theta_mv(y_all, b_all)

    def nivel1(k):
        """Ancestral de nível 1 do item do edital (ex.: II.29.4 → II.29); matéria fica como está."""
        while k in ed and ed[k]["nivel"] > 1:
            k = ed[k]["pai"]
        return k

    # pesos na prova: frequência das questões de cada tópico nos simulados 95–223 (todas, com ou sem dado da turma)
    chaves = {
        "edital_n1": lambda q: nivel1(qinfo[q]["edital"]),
        "edital": lambda q: qinfo[q]["edital"],
        "obra_secao": lambda q: f'{qinfo[q]["obra"]}|{qinfo[q]["secao"]}' if qinfo[q]["secao"] else qinfo[q]["obra"],
    }
    total_q = len(qinfo)
    topicos, taus = {}, {}
    for nivel, fk in chaves.items():
        peso = collections.Counter(fk(q) for q in qinfo)
        grupos = collections.defaultdict(list)
        for q in comuns:
            grupos[fk(q)].append(q)
        tau = estimar_tau([(np.array([resp[q] for q in g]), np.array([b[q][0] for q in g]))
                           for g in grupos.values()], th)
        taus[nivel] = tau
        res = {}
        for k, g in grupos.items():
            y = np.array([resp[q] for q in g]); bb = np.array([b[q][0] for q in g])
            pe = sig(th - bb)
            d, d_se = delta_laplace(y, bb, th, tau)
            pt = np.array([turma[q]["p_turma"] for q in g])
            w = peso[k] / total_q
            res[k] = {
                "rotulo": ed.get(k, {}).get("caminho", k) if nivel.startswith("edital") else k,
                "n": len(g), "n_total_simulados": peso[k], "peso_prova": round(w, 5),
                "p_turma": round(float(pt.mean()), 4),
                "b_medio": round(float(bb.mean()), 3),
                "b_ep": round(float(bb.std(ddof=1) / math.sqrt(len(g))), 3) if len(g) > 1 else None,
                "acerto_usuario": round(float(y.mean()), 4),
                "acerto_esperado": round(float(pe.mean()), 4),
                "z": round(float((y.sum() - pe.sum()) / math.sqrt(np.sum(pe * (1 - pe)))), 2),
                "delta": round(d, 3), "delta_ep": round(d_se, 3),
                "ganho_100q": round(float(w * 100 * np.mean(pe - sig(th + d - bb))), 3),
            }
        topicos[nivel] = res

    # Monte Carlo (item de nível 1 do edital)
    NV = "edital_n1"
    rng = np.random.default_rng(a.seed)
    top = edital_top(topicos[NV], a.top)
    ks = [k for k in topicos[NV]]
    pesos = np.array([topicos[NV][k]["peso_prova"] for k in ks]); pesos /= pesos.sum()
    bpool = {k: np.array([b[q][0] for q in comuns if chaves[NV](q) == k]) for k in ks}
    dmu = np.array([topicos[NV][k]["delta"] for k in ks])
    dse = np.array([topicos[NV][k]["delta_ep"] for k in ks])
    eh_top = np.array([k in top for k in ks])
    antes, depois = np.empty(a.sims), np.empty(a.sims)
    for i in range(a.sims):
        t = rng.normal(th, th_se)
        dl = rng.normal(dmu, dse)
        dl2 = np.where(eh_top, np.maximum(dl, 0), dl)
        cont = rng.multinomial(a.n_prova, pesos)
        sa = sd = 0.0
        for j in np.nonzero(cont)[0]:
            bq = rng.choice(bpool[ks[j]], cont[j])
            u = rng.random(cont[j])
            sa += np.sum(u < sig(t + dl[j] - bq)); sd += np.sum(u < sig(t + dl2[j] - bq))
        antes[i], depois[i] = sa / a.n_prova, sd / a.n_prova

    def resumo(x):
        return {"media": round(float(x.mean()), 4), "p10": round(float(np.percentile(x, 10)), 4),
                "p50": round(float(np.percentile(x, 50)), 4), "p90": round(float(np.percentile(x, 90)), 4)}

    mc = {"nivel": NV, "n_prova": a.n_prova, "simulacoes": a.sims, "top_n": a.top, "topicos_corrigidos": top,
          "antes": resumo(antes), "depois": resumo(depois),
          "ganho_medio_pp": round(float((depois - antes).mean() * 100), 2)}

    pt_all = np.array([turma[q]["p_turma"] for q in comuns])
    cortes = np.quantile(pt_all, [0.2, 0.4, 0.6, 0.8])
    fx = np.digitize(pt_all, cortes)
    validacao = [{"quintil": i + 1, "p_turma_min": round(float(pt_all[fx == i].min()), 3),
                  "p_turma_max": round(float(pt_all[fx == i].max()), 3), "n": int((fx == i).sum()),
                  "p_turma_media": round(float(pt_all[fx == i].mean()), 4),
                  "acerto_usuario": round(float(y_all[fx == i].mean()), 4),
                  "previsto_rasch": round(float(sig(th - b_all[fx == i]).mean()), 4)} for i in range(5)]
    sims = sorted({turma[q]["simulado"] for q in comuns})
    meta = {
        "gerado_em": date.today().isoformat(), "modelo": "Rasch 1PL, b de p_turma, θ por MV, δ_t por Laplace",
        "questoes_turma": len(turma), "questoes_comuns": len(comuns), "simulados": sims,
        "s_turma": round(s, 3), "s_fonte": s_fonte, "tau": {k: round(v, 3) for k, v in taus.items()},
        "theta": round(th, 3), "theta_ep": round(th_se, 3),
        "acerto_usuario_comuns": round(float(y_all.mean()), 4),
        "p_turma_medio_comuns": round(float(np.mean([turma[q]["p_turma"] for q in comuns])), 4),
        "media_notas_turma": {str(k): v for k, v in sorted(notas.items())},
        "validacao_quintis": validacao,
    }
    questoes = {}
    for q in turma:
        bq, se = b[q]
        questoes[q] = {"simulado": turma[q]["simulado"], "p_turma": turma[q]["p_turma"], "n_turma": turma[q]["n_turma"],
                       "b": round(bq, 3), "b_ep": round(se, 3) if se else None,
                       "p_esperado_usuario": round(float(sig(th - bq)), 4),
                       "acerto_usuario": resp.get(q), "edital": qinfo[q]["edital"], "obra": qinfo[q]["obra"],
                       "secao": qinfo[q]["secao"]}
        if turma[q]["dist"]:
            questoes[q]["dist"] = turma[q]["dist"]
    out = {"meta": meta, "questoes": questoes, "topicos": topicos, "monte_carlo": mc}
    CURSO.mkdir(parents=True, exist_ok=True)
    SAIDA_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    relatorio(out, a.top)
    print(f"θ = {th:.2f} ± {th_se:.2f} | {len(comuns)} questões comuns | s = {s:.2f} ({s_fonte})")
    print(f"Monte Carlo ({a.n_prova} q): {mc['antes']['media']:.1%} → {mc['depois']['media']:.1%}")
    print(f"→ {SAIDA_JSON.relative_to(RAIZ)}  {SAIDA_MD.relative_to(RAIZ)}")


def edital_top(res, n):
    cand = [(v["ganho_100q"], k) for k, v in res.items() if v["n"] >= MIN_Q_TOPICO and v["ganho_100q"] > 0]
    return [k for _, k in sorted(cand, reverse=True)[:n]]


def pct(x):
    return f"{x * 100:.0f}%"


def relatorio(out, n):
    m, mc, T = out["meta"], out["monte_carlo"], out["topicos"]
    erros = [v["n"] * (1 - v["acerto_usuario"]) for v in m["validacao_quintis"]]
    L = [
        "# Dificuldade da turma × desempenho",
        "",
        f"Gerado por `scripts/dificuldade.py` em {m['gerado_em']}. Dados: `desempenho/curso/` (local) e "
        "`desempenho/desempenho.sqlite`. Números completos em `desempenho/curso/dificuldade.json`.",
        "",
        "## Método",
        f"- {m['questoes_comuns']} questões com % de acerto da turma e resposta sua, simulados "
        f"{m['simulados'][0]}–{m['simulados'][-1]} ({len(m['simulados'])} simulados).",
        "- Rasch (1PL): P(acerto) = σ(θ − b). Dificuldade b vem do % da turma, corrigido pela dispersão da "
        f"turma (s = {m['s_turma']}; {m['s_fonte']}).",
        f"- Sua habilidade: θ = {m['theta']} ± {m['theta_ep']} (turma = 0). Nessas questões você acertou "
        f"{pct(m['acerto_usuario_comuns'])}; a turma, {pct(m['p_turma_medio_comuns'])}.",
        f"- Por tópico, desvio δ (encolhido, τ = {m['tau'][mc['nivel']]}): δ < 0 = erra mais do que sua θ prevê.",
        "- Ganho = peso do tópico nos simulados × (acerto previsto − acerto estimado) × 100 = pontos a cada 100 "
        "questões.",
        "",
        "## Conclusão",
        f"- Seus erros por quintil de dificuldade (1 = mais difícil para a turma): "
        + ", ".join(f"{e / sum(erros):.0%}" for e in erros) + ".",
        f"- Corrigir as {n} maiores lacunas rende ≈ {mc['ganho_medio_pp']:+.1f} p.p. na prova simulada: a margem em "
        "tópicos fáceis para a turma é pequena; o grosso dos pontos perdidos está nas questões difíceis para todos.",
        "",
        "Validação (questões em quintis do % da turma):",
        "",
        "| Quintil | % turma | Você | Previsto |", "|---|---|---|---|",
        *[f"| {v['quintil']} | {pct(v['p_turma_min'])}–{pct(v['p_turma_max'])} | {pct(v['acerto_usuario'])} | "
          f"{pct(v['previsto_rasch'])} |" for v in m["validacao_quintis"]],
        "",
        f"## Top {n} lacunas (item do edital, nível 1)",
        "",
        "| # | Item | n | Turma | Você | Previsto | δ ± ep | Ganho/100q |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for i, k in enumerate(mc["topicos_corrigidos"], 1):
        v = T[mc["nivel"]][k]
        rot = v["rotulo"].split(" > ")[-1][:60]
        L.append(f"| {i} | {k} {rot} | {v['n']} | {pct(v['p_turma'])} | {pct(v['acerto_usuario'])} | "
                 f"{pct(v['acerto_esperado'])} | {v['delta']:+.2f} ± {v['delta_ep']:.2f} | {v['ganho_100q']:.2f} |")
    soma = sum(T[mc["nivel"]][k]["ganho_100q"] for k in mc["topicos_corrigidos"])
    L += ["", f"Soma dos ganhos do top {n}: {soma:.1f} pontos/100q. Itens-folha: `topicos.edital` no JSON."]
    os_top = sorted(((v["ganho_100q"], k) for k, v in T["obra_secao"].items() if v["n"] >= MIN_Q_TOPICO),
                    reverse=True)[:10]
    L += ["", "## Top 10 por obra|seção", "", "| Obra|seção | n | Turma | Você | Ganho/100q |", "|---|---|---|---|---|"]
    for g, k in os_top:
        v = T["obra_secao"][k]
        L.append(f"| {k} | {v['n']} | {pct(v['p_turma'])} | {pct(v['acerto_usuario'])} | {g:.2f} |")
    A, D = mc["antes"], mc["depois"]
    L += [
        "",
        f"## Simulação ({mc['simulacoes']:,} provas de {mc['n_prova']} questões)".replace(",", "."),
        "",
        "| | Média | P10 | P90 |", "|---|---|---|---|",
        f"| Hoje | {pct(A['media'])} | {pct(A['p10'])} | {pct(A['p90'])} |",
        f"| Top {n} corrigidos | {pct(D['media'])} | {pct(D['p10'])} | {pct(D['p90'])} |",
        "",
        f"Ganho médio: {mc['ganho_medio_pp']:+.1f} p.p.",
        "",
        "## Ressalvas",
        "- A turma do curso não é a concorrência da prova; b mede dificuldade relativa a ela.",
        "- Sua θ usa todo o histórico; se você melhorou, o previsto para tópicos antigos fica subestimado.",
        "- Questões são classificadas em um único item do edital (algumas com confiança baixa).",
        "- Pesos = frequência nos simulados do curso, não na prova real.",
        "- 1PL ignora chute e discriminação diferente entre questões.",
    ]
    SAIDA_MD.parent.mkdir(parents=True, exist_ok=True)
    SAIDA_MD.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
