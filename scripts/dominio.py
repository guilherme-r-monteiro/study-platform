r"""Cálculo do nível de domínio por tópico (chamado por desempenho.py calcular).

Modelo (simples e explicável):
- Cada resposta vale acerto ∈ [0,1] e tem um peso de recência: meia-vida de MEIA_VIDA simulados (70 questões = 1
  simulado). Respostas da página web entram na mesma escala, em ordem cronológica, depois dos simulados da planilha.
- Domínio = média ponderada "encolhida" para o domínio do nível acima: (Σw·a + K·pai) / (Σw + K). Com poucos dados
  o tópico fica perto da média da matéria; com muitos, vale o próprio histórico.
- Intervalo de 80% (Beta aproximada) mostra a incerteza: tópico com poucas questões tem faixa larga.
- Peso na prova = fração das questões dos simulados que caíram no tópico (estimativa do quanto a banca cobra).
- Prioridade = peso na prova × (1 − domínio) × 100 = pontos que se espera perder a cada 100 questões de prova
  por causa deste tópico. É a base do caminho crítico.
"""
import collections, json, math, re

MEIA_VIDA = 40       # simulados
K = 4.0              # força do encolhimento para o nível de cima
FAIXAS = [(0.85, "Forte"), (0.70, "Adequado"), (0.55, "Fraco"), (0.0, "Crítico")]
MIN_DADOS = 3.0      # peso efetivo mínimo para não ser "Pouco dado"


def faixa(dom, n_peso, n):
    if n == 0:
        return "Sem dados"
    if n_peso < MIN_DADOS:
        return "Pouco dado"
    return next(r for lim, r in FAIXAS if dom >= lim)


def respostas(con):
    """Lista de (questao, acerto, posicao_em_simulados, simulado ou None, data)."""
    rows = con.execute("SELECT questao, acerto, ordem, origem, data FROM resposta WHERE acerto IS NOT NULL").fetchall()
    plan = [r for r in rows if r[3] == "planilha"]
    web = sorted((r for r in rows if r[3] != "planilha"), key=lambda r: r[4] or "")
    fim = max((r[2] for r in plan), default=0)
    out = [(q, a, o, int(o), d) for q, a, o, _, d in plan]
    out += [(q, a, fim + (i + 1) / 70, None, d) for i, (q, a, _, _, d) in enumerate(web)]
    return out


def calcular(con):
    from desempenho import CAT, FORA_NOMES, MATERIAS, NOMES
    resp = respostas(con)
    if not resp:
        print("Sem respostas.")
        return
    agora = max(p for _, _, p, _, _ in resp)
    q_info = {r[0]: r[1:] for r in con.execute("SELECT id, obra, secao, edital FROM questao")}
    edital = {r[0]: r[1:] for r in con.execute("SELECT id, materia, titulo, pai, nivel, ordem FROM edital")}
    total_q = len({q for q, *_ in resp})

    # agrega por chave em cada nível: [Σw·a, Σw, n, Σa, lista (pos, a)]
    agg = collections.defaultdict(lambda: [0.0, 0.0, 0, 0.0, [], set()])

    def soma(nivel, chave, a, w, pos, q):
        g = agg[(nivel, chave)]
        g[0] += w * a; g[1] += w; g[2] += 1; g[3] += a; g[4].append((pos, a)); g[5].add(q)

    for q, a, pos, _, _ in resp:
        obra, secao, ed = q_info.get(q, ("OUTRA", "", None))
        w = 0.5 ** ((agora - pos) / MEIA_VIDA)
        soma("geral", "geral", a, w, pos, q)
        cap = f"{obra}|{secao or 'sem capítulo'}"
        soma("obra", obra, a, w, pos, q)
        soma("capitulo", cap, a, w, pos, q)
        node = ed
        while node:  # o item e todos os seus ancestrais (a matéria é o nível 0)
            soma("edital", node, a, w, pos, q)
            node = edital[node][2] if node in edital else None

    rows = []

    def linha(nivel, chave, rotulo, pai, materia, prior, ordem=0):
        g = agg.get((nivel, chave))
        if not g:
            rows.append((nivel, chave, rotulo, pai, materia, 0, 0, 0, None, prior, None, None, None, None, None, 0, 0,
                         "Sem dados", ordem))
            return prior
        swa, sw, n, sa, hist, qs = g
        dom = (swa + K * prior) / (sw + K)
        a_, b_ = dom * (sw + K), (1 - dom) * (sw + K)
        sd = math.sqrt(a_ * b_ / ((a_ + b_) ** 2 * (a_ + b_ + 1)))
        hist.sort()
        rec = [x for _, x in hist[-15:]]
        recente = sum(rec) / len(rec)
        meio = len(hist) // 2
        tend = (sum(x for _, x in hist[meio:]) / (len(hist) - meio) - sum(x for _, x in hist[:meio]) / meio) \
            if n >= 8 else None
        peso = len(qs) / total_q
        rows.append((nivel, chave, rotulo, pai, materia, n, sa, sw, sa / n, dom, max(0, dom - 1.2816 * sd),
                     min(1, dom + 1.2816 * sd), recente, tend, int(max(p for p, _ in hist)), peso,
                     peso * (1 - dom) * 100, faixa(dom, sw, n), ordem))
        return dom

    geral = linha("geral", "geral", "Geral", None, None, 0.75)

    # edital: de cima para baixo, cada nó encolhe para o domínio do pai
    dom_ed = {}
    for iid, (mat, tit, pai, niv, ordem) in sorted(edital.items(), key=lambda x: x[1][4]):
        prior = dom_ed.get(pai, geral)
        dom_ed[iid] = linha("edital", iid, tit, pai, mat, prior, ordem)

    # obras e capítulos
    dom_obra = {}
    for (niv, chave) in list(agg):
        if niv == "obra":
            c = CAT.get(chave)
            mat = re.match(r"(I|II|III|IV|V|VI|VII)\b", (c or {}).get("materia_2A") or "")
            nome = NOMES.get(chave) or FORA_NOMES.get(chave) or (c["referencia"] if c else chave)
            dom_obra[chave] = linha("obra", chave, nome, None, mat.group(1) if mat else None, geral)
    for (niv, chave) in list(agg):
        if niv == "capitulo":
            obra, sec = chave.split("|", 1)
            linha("capitulo", chave, sec, obra, None, dom_obra.get(obra, geral), ordem_cap(sec))

    con.execute("DROP TABLE IF EXISTS dominio")
    con.execute("""CREATE TABLE dominio(nivel TEXT, chave TEXT, rotulo TEXT, pai TEXT, materia TEXT, n INTEGER,
        acertos REAL, n_peso REAL, taxa REAL, dominio REAL, ic_baixo REAL, ic_alto REAL, recente REAL, tendencia REAL,
        ultimo INTEGER, peso_prova REAL, prioridade REAL, faixa TEXT, ordem INTEGER, PRIMARY KEY(nivel, chave))""")
    con.executemany("INSERT INTO dominio VALUES(" + ",".join("?" * 19) + ")", rows)
    import datetime
    con.execute("INSERT OR REPLACE INTO meta VALUES('calculado_em', ?)",
                (datetime.datetime.now().isoformat(timespec="seconds"),))
    con.commit()
    c = collections.Counter(r[17] for r in rows if r[0] == "edital")
    print(f"Domínio geral {geral:.1%} ({len(resp)} respostas). Itens do edital: {dict(c)}")


def ordem_cap(sec):
    m = re.search(r"(\d+)", sec or "")
    return int(m.group(1)) if m else 9999
