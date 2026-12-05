"""R2 · Gravação × bibliografia.

Para cada janela de gravação (R1), as k passagens do livro mais próximas pela busca híbrida (BM25 + cosseno, fusão
por ranking), restritas à obra da gravação quando ela é conhecida → `trecho_fonte`. O cosseno é a medida de
"coberto": o limite sai da calibração (pares que o usuário confere na plataforma, `trecho_fonte_aval`), e até lá vale
o padrão `limite_coberto` de config.

Saídas (calculadas na hora, só números do banco):
  cobertura por capítulo = passagens do livro com alguma janela ≥ limite ÷ passagens do capítulo;
  lacunas = capítulos com questões do curso e nenhuma passagem coberta, pelo peso na prova;
  divergências = número com a mesma unidade na janela e na passagem, mas valor diferente (só sinal para conferir).

Capítulo de uma passagem do livro: rótulo "capítulo-página" (NCA, NI…) ou, se o rótulo é a página impressa, o
capítulo da questão mais próxima que cita página dessa obra (até 15 páginas de distância). Sem isso: sem capítulo."""
import bisect
import json
import re
import sys

from . import config, indice, trechos

K = 5
ETAPA = "fonte"


def norm_cap(secao):
    m = re.match(r"\s*Cap\.?\s*0*(\d+)", secao or "", re.I)
    return f"Cap {m[1]}" if m else None


def limite(con):
    return float(config.obter(con, "limite_coberto"))


# ------------------------------------------------------------------ capítulo das passagens do livro
def mapear_capitulos(con, ix, obras=None):
    """Preenche `livro_trecho(trecho, obra, pagina, rotulo, capitulo)` das obras pedidas (ou que faltam)."""
    feitas = {r[0] for r in con.execute("SELECT DISTINCT obra FROM livro_trecho")}
    alvo = [o for o in (obras or []) if o and o not in feitas]
    if not alvo:
        return 0
    paginas = {}
    for obra, secao, pags in con.execute("SELECT obra, secao, paginas FROM questao WHERE paginas != '' AND obra IS NOT NULL"):
        cap = norm_cap(secao)
        if not cap:
            continue
        for p in re.findall(r"\d+", pags or ""):
            paginas.setdefault(obra, []).append((int(p), cap))
    n = 0
    for obra in alvo:
        refs = sorted(paginas.get(obra, []))
        xs = [p for p, _ in refs]
        linhas = []
        for tid, pg, rot in ix.execute("SELECT id, pagina, rotulo FROM trechos WHERE codigo = ?", (obra,)):
            cap = None
            m = re.match(r"^(\d+)-(\d+)$", rot or "")
            if m:
                cap = f"Cap {int(m[1])}"
            elif (rot or "").isdigit() and xs:
                p = int(rot)
                k = bisect.bisect_left(xs, p)
                viz = [refs[j] for j in (k - 1, k) if 0 <= j < len(refs)]
                viz = [v for v in viz if abs(v[0] - p) <= 15]
                if viz:
                    cap = min(viz, key=lambda v: abs(v[0] - p))[1]
            linhas.append((tid, obra, pg, rot, cap))
        con.executemany("INSERT OR REPLACE INTO livro_trecho VALUES (?,?,?,?,?)", linhas)
        n += len(linhas)
    con.commit()
    return n


# ------------------------------------------------------------------ divergências
UNIDADES = {"no": "nó", "nos": "nó", "knot": "nó", "knots": "nó", "kt": "nó", "kts": "nó",
            "metro": "m", "metros": "m", "m": "m", "meter": "m", "meters": "m", "metre": "m", "metres": "m",
            "grau": "°", "graus": "°", "degree": "°", "degrees": "°", "°": "°", "%": "%", "porcento": "%", "percent": "%",
            "milha": "mi", "milhas": "mi", "mile": "mi", "miles": "mi", "nm": "mi",
            "hora": "h", "horas": "h", "hour": "h", "hours": "h", "minuto": "min", "minutos": "min", "minutes": "min",
            "segundo": "s", "segundos": "s", "seconds": "s", "tonelada": "t", "toneladas": "t", "tons": "t", "tonnes": "t",
            "pe": "ft", "pes": "ft", "feet": "ft", "foot": "ft", "ft": "ft", "hpa": "hPa", "milibares": "hPa", "mb": "hPa",
            "cabo": "cabo", "cabos": "cabo", "cables": "cabo", "dias": "d", "days": "d", "anos": "a", "years": "a"}
RE_NUM = re.compile(r"(\d+(?:[.,]\d+)?)\s*(%|°|[a-zA-ZçÇãõéêóôíú]+)")


def numeros(texto):
    """{unidade: {valores}} dos números seguidos de unidade conhecida."""
    import unicodedata
    out = {}
    for v, u in RE_NUM.findall(texto or ""):
        u = "".join(c for c in unicodedata.normalize("NFD", u.lower()) if unicodedata.category(c) != "Mn")
        if u in UNIDADES:
            out.setdefault(UNIDADES[u], set()).add(float(v.replace(",", ".")))
    return out


def divergencias(texto_janela, texto_livro):
    """[(unidade, valor da janela, valores do livro)] quando a unidade aparece nos dois e o valor não bate."""
    a, b = numeros(texto_janela), numeros(texto_livro)
    return [(u, v, sorted(b[u])) for u in a if u in b for v in sorted(a[u]) if v not in b[u]]


# ------------------------------------------------------------------ etapa do pipeline
def _expansao():
    """Expansão pelo glossário (português → inglês) do scripts/search.py, lida uma vez."""
    try:
        sys.path.insert(0, str(config.BASE / "scripts"))
        import search
        return search.expand
    except Exception:
        return lambda q: []


def atualizar(con, ix, embed=None, novas=None, aviso=print, livros=None):
    """Liga as janelas das gravações ainda não ligadas às passagens do livro."""
    pend = [r[0] for r in con.execute("""SELECT chave FROM janela_gravacao WHERE chave NOT IN
                                          (SELECT chave FROM etapa_gravacao WHERE etapa = ?)""", (ETAPA,))]
    mapear_capitulos(con, ix, set(indice.catalogo()))   # toda a bibliografia (só as obras que faltam; sem vetores)
    if not pend:
        return []
    livros = livros or indice.Livros(ix)
    expandir = _expansao()
    obra_de = dict(con.execute("""SELECT u.chave, COALESCE(u.obra, t.obra) FROM gravacao_unica u
                                  LEFT JOIN giro_topico t ON t.id = u.topico"""))
    for chave in pend:
        obra = obra_de.get(chave)
        obras = [obra] if obra and (livros.cods == obra).any() else None
        js = con.execute("SELECT id, texto FROM janela WHERE chave = ?", (chave,)).fetchall()
        vs = trechos.vetores_janelas(con, ix, [j[0] for j in js])
        con.executemany("DELETE FROM trecho_fonte WHERE janela = ?", [(j[0],) for j in js])
        con.executemany("DELETE FROM divergencia WHERE janela = ?", [(j[0],) for j in js])
        for jid, texto in js:
            if jid not in vs:
                continue
            res = livros.buscar(vs[jid], texto, obras, K, expandir(texto))
            con.executemany("INSERT OR REPLACE INTO trecho_fonte(janela, trecho, obra, pagina, rotulo, cosseno, rrf, posicao) "
                            "VALUES (?,?,?,?,?,?,?,?)",
                            [(jid, t, o, p, r, round(c, 4), round(s, 5), k) for k, (t, o, p, r, c, s) in enumerate(res)])
            if res:
                t = res[0]
                for u, v, ls in divergencias(texto, livros.texto(t[0])):
                    con.execute("INSERT INTO divergencia(janela, trecho, unidade, valor_janela, valores_livro) VALUES (?,?,?,?,?)",
                                (jid, t[0], u, v, json.dumps(ls)))
        if obra and obra not in {r[0] for r in con.execute("SELECT DISTINCT obra FROM livro_trecho")}:
            mapear_capitulos(con, ix, [obra])
        con.execute("INSERT OR REPLACE INTO etapa_gravacao(chave, etapa, em) VALUES (?, ?, ?)", (chave, ETAPA, trechos.agora()))
        con.commit()
        if aviso:
            aviso(f"  livro: {chave.split('|')[0]} · {len(js)} janelas → {obra or 'todas as obras'}")
    return pend


trechos.ETAPAS.append(("fontes", atualizar))


# ------------------------------------------------------------------ saídas
# ------------------------------------------------------------------ visão da bibliografia (obra → capítulo → página)
def _num_cap(c):
    return (c is None or c == "—", int(re.sub(r"\D", "", c or "") or 0), c or "")


def _pesos(con):
    """Questões do curso (SP, válidas) por obra e por (obra, capítulo); peso = fração do total de questões SP."""
    por_obra, por_cap, pags = {}, {}, {}
    total = 0
    for obra, secao, paginas in con.execute("""SELECT obra, secao, paginas FROM questao WHERE origem = 'SP'
                                              AND id NOT IN (SELECT questao FROM questao_invalida)"""):
        total += 1
        if not obra:
            continue
        cap = norm_cap(secao) or "—"
        por_obra[obra] = por_obra.get(obra, 0) + 1
        por_cap[(obra, cap)] = por_cap.get((obra, cap), 0) + 1
        for pg in set(re.findall(r"\d+", paginas or "")):
            pags[(obra, pg)] = pags.get((obra, pg), 0) + 1
    return total or 1, por_obra, por_cap, pags


def _cobertas(con, obra=None):
    """{trecho do livro: melhor cosseno} das passagens com alguma janela ≥ limite."""
    filtro, args = ("AND obra = ?", (obra,)) if obra else ("", ())
    return dict(con.execute(f"SELECT trecho, MAX(cosseno) FROM trecho_fonte WHERE cosseno >= ? {filtro} GROUP BY trecho",
                            (limite(con), *args)))


def acervo_transcrito(con):
    """Gravações únicas da fila de transcrição (sem os giros 2..N, que não são transcritos) e quantas já estão."""
    from . import audio
    feitas = set(trechos.transcritas(con))
    tot = feitas_n = seg = seg_f = 0
    for chave, nome, dur in con.execute("SELECT chave, nome, duracao_s FROM gravacao_unica"):
        f = chave in feitas
        if audio.giro_seguinte(nome) and not f:
            continue
        tot += 1
        seg += dur or 0
        if f:
            feitas_n += 1
            seg_f += dur or 0
    return {"gravacoes": tot, "transcritas": feitas_n, "horas": seg / 3600, "horas_transcritas": seg_f / 3600,
            "pct": seg_f / seg if seg else None}


def gravacoes_por_obra(con):
    """{obra: [total, transcritas]} das gravações únicas (obra da gravação ou do tópico)."""
    from . import audio
    feitas = set(trechos.transcritas(con))
    out = {}
    for chave, nome, obra in con.execute("""SELECT u.chave, u.nome, COALESCE(u.obra, t.obra) FROM gravacao_unica u
                                           LEFT JOIN giro_topico t ON t.id = u.topico"""):
        if not obra or (audio.giro_seguinte(nome) and chave not in feitas):
            continue
        o = out.setdefault(obra, [0, 0])
        o[0] += 1
        o[1] += chave in feitas
    return out


def bibliografia(con, ix, lacunas_n=12):
    """Toda a bibliografia indexada: por obra, peso na prova, passagens cobertas por gravação e gravações transcritas;
    e as lacunas mais cobradas (capítulos com peso e nenhuma passagem coberta). Ordem: peso na prova."""
    cat = indice.catalogo()
    mapear_capitulos(con, ix, list(cat))
    total, por_obra, por_cap, _ = _pesos(con)
    cob = _cobertas(con)
    grav = gravacoes_por_obra(con)
    obras, caps = {}, {}
    for tid, obra, cap in con.execute("SELECT trecho, obra, COALESCE(capitulo, '—') FROM livro_trecho"):
        o = obras.setdefault(obra, [0, 0])
        c = caps.setdefault((obra, cap), [0, 0])
        o[0] += 1
        c[0] += 1
        if tid in cob:
            o[1] += 1
            c[1] += 1
    lista = []
    for obra, (n, k) in obras.items():
        g = grav.get(obra, [0, 0])
        lista.append({"obra": obra, "materia": (cat.get(obra) or {}).get("materia_2A"), "peso": por_obra.get(obra, 0) / total,
                      "questoes": por_obra.get(obra, 0), "passagens": n, "cobertas": k, "pct": k / n if n else None,
                      "gravacoes": g[0], "transcritas": g[1]})
    lista.sort(key=lambda x: (-x["peso"], x["obra"]))
    ponderada = sum(x["peso"] * (x["pct"] or 0) for x in lista) / (sum(x["peso"] for x in lista) or 1)
    lac = []
    for (obra, cap), q in por_cap.items():
        if cap == "—" or obra not in obras:
            continue
        n, k = caps.get((obra, cap), [0, 0])
        if k == 0 and n:          # capítulo sem texto na base (n = 0) não entra: não dá para medir
            g = grav.get(obra, [0, 0])
            lac.append({"obra": obra, "capitulo": cap, "peso": q / total, "questoes": q, "passagens": n,
                        "gravacoes": g[0], "transcritas": g[1]})
    lac.sort(key=lambda x: -x["peso"])
    return {"limite": limite(con), "obras": lista, "pct_ponderado": ponderada, "lacunas": lac[:lacunas_n],
            "acervo": acervo_transcrito(con), "questoes_sp": total}


def capitulos(con, obra):
    """Capítulos da obra: peso na prova, passagens cobertas e a melhor gravação; ordem: peso."""
    total, _, por_cap, _ = _pesos(con)
    cob = _cobertas(con, obra)
    caps = {}
    for tid, cap in con.execute("SELECT trecho, COALESCE(capitulo, '—') FROM livro_trecho WHERE obra = ?", (obra,)):
        c = caps.setdefault(cap, [0, 0])
        c[0] += 1
        c[1] += tid in cob
    for (o, cap), q in por_cap.items():
        if o == obra:
            caps.setdefault(cap, [0, 0])
    out = [{"capitulo": cap, "peso": por_cap.get((obra, cap), 0) / total, "questoes": por_cap.get((obra, cap), 0),
            "passagens": n, "cobertas": k, "pct": k / n if n else None} for cap, (n, k) in caps.items()]
    out.sort(key=lambda x: (x["capitulo"] == "—", -x["peso"], _num_cap(x["capitulo"])))
    return out


def paginas(con, obra, capitulo):
    """Páginas do capítulo (rótulo do livro): questões que citam a página, passagens cobertas e a melhor janela."""
    _, _, _, pags = _pesos(con)
    lim = limite(con)
    cap_sql, args = ("l.capitulo IS NULL", (obra,)) if capitulo in (None, "", "—") else ("l.capitulo = ?", (obra, capitulo))
    rows = con.execute(f"""SELECT l.rotulo, l.pagina, COUNT(*) n,
               SUM(EXISTS(SELECT 1 FROM trecho_fonte f WHERE f.trecho = l.trecho AND f.cosseno >= ?)) k
               FROM livro_trecho l WHERE l.obra = ? AND {cap_sql} GROUP BY l.rotulo, l.pagina""", (lim, *args)).fetchall()
    out = []
    for rot, pg, n, k in rows:
        num = (rot or "").split("-")[-1] if rot else str(pg)
        melhor = con.execute("""SELECT f.cosseno, j.inicio, j.fim, u.gid, u.nome FROM livro_trecho l
                   JOIN trecho_fonte f ON f.trecho = l.trecho JOIN janela j ON j.id = f.janela
                   JOIN gravacao_unica u ON u.chave = j.chave
                   WHERE l.obra = ? AND l.pagina = ? AND f.cosseno >= ? ORDER BY f.cosseno DESC LIMIT 1""",
                             (obra, pg, lim)).fetchone() if k else None
        out.append({"rotulo": rot or str(pg), "pagina": pg, "questoes": pags.get((obra, num), 0), "passagens": n,
                    "cobertas": k, "melhor": dict(melhor) if melhor else None})
    out.sort(key=lambda x: x["pagina"])
    return out


def lista_divergencias(con, obra=None, limite_itens=50):
    filtro, args = ("AND f.obra = ?", (obra,)) if obra else ("", ())
    return [dict(r) for r in con.execute(f"""
        SELECT d.janela, d.trecho, d.unidade, d.valor_janela, d.valores_livro, j.inicio, j.fim, u.gid, u.nome,
               f.obra, f.pagina, f.rotulo, f.cosseno
        FROM divergencia d JOIN janela j ON j.id = d.janela JOIN gravacao_unica u ON u.chave = j.chave
        JOIN trecho_fonte f ON f.janela = d.janela AND f.trecho = d.trecho
        WHERE f.cosseno >= ? {filtro} ORDER BY f.cosseno DESC LIMIT ?""", (limite(con), *args, limite_itens))]


# ------------------------------------------------------------------ calibração
ALVO_CALIBRACAO = 40


def proximo_par(con, aleatorio=None):
    """Próximo par (janela, 1ª passagem) para conferir: cobre a faixa de cossenos por igual (estratos de 0,1)."""
    import random
    rnd = aleatorio or random.Random()
    feitos = {(a, b) for a, b in con.execute("SELECT janela, trecho FROM trecho_fonte_aval")}
    por_faixa = {}
    for a, b, c in con.execute("SELECT janela, trecho, cosseno FROM trecho_fonte WHERE posicao = 0"):
        if (a, b) not in feitos:
            por_faixa.setdefault(min(9, max(0, int(c * 10))), []).append((a, b, c))
    if not por_faixa:
        return None
    cont = {}
    for (a, b) in feitos:
        r = con.execute("SELECT cosseno FROM trecho_fonte WHERE janela = ? AND trecho = ?", (a, b)).fetchone()
        if r:
            f = min(9, max(0, int(r[0] * 10)))
            cont[f] = cont.get(f, 0) + 1
    faixa = min(por_faixa, key=lambda f: (cont.get(f, 0), rnd.random()))
    return rnd.choice(por_faixa[faixa])


def calibrar(con):
    """Limite de cosseno que mais acerta os pares conferidos (empate: o menor). Grava em `parametro` com ≥10 pares
    e pelo menos um sim e um não. Devolve {n, limite, acuracia}."""
    pares = con.execute("""SELECT f.cosseno, a.ok FROM trecho_fonte_aval a JOIN trecho_fonte f
                           ON f.janela = a.janela AND f.trecho = a.trecho""").fetchall()
    n = len(pares)
    if n < 10 or len({ok for _, ok in pares}) < 2:
        return {"n": n, "limite": limite(con), "acuracia": None, "calibrado": False}
    melhor = max(sorted({round(c, 2) for c, _ in pares}),
                 key=lambda t: (sum((c >= t) == bool(ok) for c, ok in pares), -t))
    acc = sum((c >= melhor) == bool(ok) for c, ok in pares) / n
    con.execute("INSERT OR REPLACE INTO parametro(chave, valor, alterado_em) VALUES ('limite_coberto', ?, ?)",
                (json.dumps(melhor), trechos.agora()))
    con.commit()
    return {"n": n, "limite": melhor, "acuracia": acc, "calibrado": True}
