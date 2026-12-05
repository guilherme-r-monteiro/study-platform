"""Matriz de maturidade da bibliografia e leitor das seções (texto dos PowerPoints, `pscpp/bibliografia.py`).

Nível por seção: 0 fora (obra cobrada sem PPT) · 1 na plataforma · 2 gravado (azul no PPT; a confirmação pela
transcrição vem depois) · 3 revisado (cards e questões, depois). Peso = fatia da prova com recência
(`desempenho`, meia-vida em simulados).

- GET /api/matriz                -> obras com PPT (por peso), obras cobradas que estão fora, lacunas mais cobradas e
                                    acervo transcrito (a antiga aba Acervo › Cobertura, agora sobre o texto da plataforma)
- GET /api/matriz/obra/{obra}    -> capítulos e seções da obra
- GET /api/biblio/secao/{id}     -> parágrafos em HTML (com o trecho de gravação que os cobre), anterior/próxima,
                                    questões, gravações e tópicos ligados
- GET /api/topico/{id}/secoes    -> seções da bibliografia ligadas ao tópico do giro
- GET /api/topico/{id}/ouvir     -> gravações que cobrem essas seções, na ordem do texto
"""
from collections import OrderedDict

from fastapi import APIRouter, HTTPException

from . import atividade, cobertura, desempenho, gravar

CORES = ("azul", "cinza", "preto", "vermelho", "roxo")
ESTADOS = CORES + ("ouvido", "gravado")  # gravado = azul ∪ ouvido pela transcrição (pscpp/nivel2.py)


def _fracoes(r, total="chars"):
    t = r[total] or 0
    return {k: (r[k] / t if t else 0.0) for k in ESTADOS}


def _pesos(con):
    r = desempenho.no(con, "geral", "curso", modo="bib")
    return {f["no"][2:]: (f["peso"] or 0.0, f["rotulo"]) for f in r["filhos"]}


def visao(con):
    pesos = _pesos(con)
    linhas = con.execute(f"""
        SELECT s.obra, MAX(a.obra_incerta) incerta, COUNT(*) secoes, SUM(s.chars) chars,
               {', '.join(f'SUM(s.{k}) {k}' for k in ESTADOS)}
        FROM biblio_secao s JOIN biblio_arquivo a ON a.arquivo = s.arquivo GROUP BY s.obra""").fetchall()
    obras, tot = [], dict.fromkeys(("chars",) + ESTADOS, 0)
    for r in linhas:
        peso, rot = pesos.get(r["obra"], (0.0, r["obra"]))
        obras.append({"obra": r["obra"], "rotulo": rot, "incerta": bool(r["incerta"]), "peso": peso,
                      "secoes": r["secoes"], "chars": r["chars"], **_fracoes(r)})
        for k in tot:
            tot[k] += r[k] or 0
    obras.sort(key=lambda o: (-o["peso"], -o["chars"]))
    tem = {o["obra"] for o in obras}
    fora = sorted(({"obra": o, "rotulo": rot, "peso": p} for o, (p, rot) in pesos.items() if o not in tem and p > 0),
                  key=lambda o: -o["peso"])
    peso_ppt = sum(o["peso"] for o in obras)
    azul_peso = sum(o["peso"] * o["gravado"] for o in obras)
    return {"obras": obras, "fora": fora, "lacunas": lacunas(con, pesos), "transcrito": cobertura.acervo_transcrito(con),
            "total": {"chars": tot["chars"], **_fracoes(tot), "peso_ppt": peso_ppt,
                      "peso_fora": sum(o["peso"] for o in fora), "azul_peso": azul_peso / peso_ppt if peso_ppt else 0}}


def lacunas(con, pesos=None, n=8):
    """Capítulos mais cobrados e menos gravados: peso do capítulo = peso da obra × fração das questões SP da obra
    (ligadas ao texto, questao_secao) que caem no capítulo; ordem = peso × (1 − gravado). Obra sem capítulos: a
    unidade é a seção."""
    pesos = pesos or _pesos(con)
    q = {(r[0], r[1]): r[2] for r in con.execute("""
        SELECT s.obra, COALESCE(s.capitulo, '§' || s.id), COUNT(DISTINCT x.questao) FROM questao_secao x
        JOIN biblio_secao s ON s.id = x.secao JOIN questao q ON q.id = x.questao
        WHERE x.rank = 1 AND q.origem = 'SP' GROUP BY 1, 2""")}
    por_obra = {}
    for (o, _), k in q.items():
        por_obra[o] = por_obra.get(o, 0) + k
    out = []
    for o, cap, ch, gr, sid, tit in con.execute("""SELECT obra, COALESCE(capitulo, '§' || id), SUM(chars), SUM(gravado),
                                                 MIN(id), MAX(COALESCE(capitulo, titulo))
                                                 FROM biblio_secao GROUP BY 1, 2 HAVING SUM(chars) > 0"""):
        k = q.get((o, cap), 0)
        if not k:
            continue
        peso = pesos.get(o, (0.0, o))[0] * k / por_obra[o]
        g = (gr or 0) / ch
        out.append({"obra": o, "rotulo": pesos.get(o, (0, o))[1], "capitulo": tit, "secao": sid, "questoes": k,
                    "unidade": "secao" if cap.startswith("§") else "capitulo",
                    "peso": peso, "gravado": g, "_ordem": peso * (1 - g)})
    out.sort(key=lambda x: -x["_ordem"])
    return [{k: v for k, v in x.items() if k != "_ordem"} for x in out[:n] if x["_ordem"] > 0]


def obra(con, obra_):
    linhas = con.execute(f"""SELECT id, capitulo, titulo, chars, paragrafos, {', '.join(ESTADOS)} FROM biblio_secao
                             WHERE obra = ? ORDER BY arquivo, ordem""", (obra_,)).fetchall()
    if not linhas:
        raise HTTPException(404, "obra sem PowerPoint")
    pesos = _pesos(con)
    caps = OrderedDict()
    for r in linhas:
        c = caps.setdefault(r["capitulo"] or "—", {"capitulo": r["capitulo"] or "—", "secoes": [], "chars": 0,
                                                   **dict.fromkeys(ESTADOS, 0)})
        c["secoes"].append({"id": r["id"], "titulo": r["titulo"], "chars": r["chars"], **_fracoes(r)})
        c["chars"] += r["chars"]
        for k in ESTADOS:
            c[k] += r[k] or 0
    tot = {k: sum(c[k] for c in caps.values()) for k in ("chars",) + ESTADOS}
    capitulos = [{**{k: v for k, v in c.items() if k not in ESTADOS}, **_fracoes(c)} for c in caps.values()]
    peso, rot = pesos.get(obra_, (0.0, obra_))
    arquivos = [r[0] for r in con.execute("SELECT arquivo FROM biblio_arquivo WHERE obra = ? ORDER BY arquivo", (obra_,))]
    return {"obra": obra_, "rotulo": rot, "peso": peso, "chars": tot["chars"], **_fracoes(tot),
            "capitulos": capitulos, "arquivos": arquivos}


def secao(con, sid):
    s = con.execute("SELECT * FROM biblio_secao WHERE id = ?", (sid,)).fetchone()
    if not s:
        raise HTTPException(404)
    viz = con.execute("""SELECT id FROM biblio_secao WHERE obra = ? ORDER BY arquivo, ordem""", (s["obra"],)).fetchall()
    ids = [v[0] for v in viz]
    i = ids.index(sid)
    ouv = {r[0]: (_gravacao(con, r[1])[0], r[2], r[3]) for r in con.execute("""
        SELECT o.paragrafo, j.chave, j.inicio, j.fim FROM biblio_ouvido o JOIN janela j ON j.id = o.janela
        JOIN biblio_paragrafo p ON p.id = o.paragrafo
        WHERE p.secao = ? ORDER BY o.cosseno""", (sid,))}  # o mais parecido fica por último (vence)
    pars = [{"html": p["html"], "titulo": bool(p["titulo"]), "ouvido": ouv.get(p["id"])} for p in con.execute(
        "SELECT id, html, titulo FROM biblio_paragrafo WHERE secao = ? ORDER BY ordem", (sid,))]
    rot = _pesos(con).get(s["obra"], (0, s["obra"]))[1]
    return {**ligados(con, sid), "estado": atividade.estado_secao(con, sid), "minhas": gravar.da_secao(con, sid), "id": sid, "obra": s["obra"], "rotulo": rot, "capitulo": s["capitulo"], "titulo": s["titulo"],
            "chars": s["chars"], **_fracoes(s), "paragrafos": pars, "posicao": i + 1, "total": len(ids),
            "anterior": ids[i - 1] if i > 0 else None, "proxima": ids[i + 1] if i + 1 < len(ids) else None}


def _gravacao(con, chave):
    """(gid, nome, duração) da gravação única de chave "nome minúsculo|bytes", pelo índice ix_gravacao_chave
    (a vista gravacao_unica agrupa a tabela inteira e deixava o leitor lento)."""
    nome, _, b = chave.rpartition("|")
    r = con.execute("SELECT MAX(rowid), MAX(nome), MAX(duracao_s) FROM gravacao WHERE lower(nome) = ? AND bytes = ?",
                    (nome, int(b or 0))).fetchone()
    return (r[0], r[1], r[2]) if r and r[0] else (None, None, None)


def ligados(con, sid):
    """O que cruza com a seção: questões (SP/IA) que ela responde, gravações que a cobrem e tópicos do giro."""
    qs = [dict(r) for r in con.execute("""
        SELECT q.id, q.origem, q.simulado, q.numero, substr(q.texto, 1, 220) texto,
               (SELECT COUNT(*) FROM resposta r WHERE r.questao = q.id) respostas,
               (SELECT SUM(r.acerto) FROM resposta r WHERE r.questao = q.id) acertos
        FROM questao_secao x JOIN questao q ON q.id = x.questao WHERE x.secao = ? AND x.rank = 1
        ORDER BY q.origem DESC, q.simulado DESC, q.numero LIMIT 40""", (sid,))]
    gs = []
    for chave, ini, n in con.execute("""
            SELECT j.chave, MIN(j.inicio), COUNT(DISTINCT o.paragrafo) n
            FROM biblio_ouvido o JOIN biblio_paragrafo p ON p.id = o.paragrafo JOIN janela j ON j.id = o.janela
            WHERE p.secao = ? GROUP BY j.chave ORDER BY n DESC""", (sid,)).fetchall():
        gid, nome, dur = _gravacao(con, chave)
        if gid:
            gs.append({"gid": gid, "nome": nome, "duracao_s": dur, "inicio": ini, "paragrafos": n})
    ts = [dict(r) for r in con.execute("""
        SELECT t.id, t.titulo, t.giro, MAX(x.origem = 'gravacao') por_gravacao FROM topico_secao x
        JOIN giro_topico t ON t.id = x.topico WHERE x.secao = ? GROUP BY t.id ORDER BY por_gravacao DESC, t.titulo""",
        (sid,))]
    return {"questoes": qs, "gravacoes": gs, "topicos": ts}


def secoes_do_topico(con, tid):
    """Seções ligadas ao tópico, na ordem da obra (as das gravações do tópico primeiro na dúvida)."""
    return [dict(r) for r in con.execute("""
        SELECT s.id, s.obra, s.capitulo, s.titulo, s.chars, 1.0 * s.gravado / MAX(s.chars, 1) gravado,
               MAX(x.origem = 'gravacao') por_gravacao, MAX(x.score) score
        FROM topico_secao x JOIN biblio_secao s ON s.id = x.secao WHERE x.topico = ?
        GROUP BY s.id ORDER BY s.arquivo, s.ordem""", (tid,))]


def ouvir_topico(con, tid):
    """Gravações (suas ou de IA) que a transcrição liga às seções do tópico, na ordem do texto: cada uma com o
    ponto em que começa a cobrir o tópico e quantos parágrafos cobre."""
    out = []
    for chave, ini, n, sec in con.execute("""
            SELECT j.chave, MIN(j.inicio), COUNT(DISTINCT o.paragrafo), MIN(printf('%s|%06d', s.arquivo, s.ordem))
            FROM (SELECT DISTINCT secao FROM topico_secao WHERE topico = ?) x JOIN biblio_secao s ON s.id = x.secao
            JOIN biblio_paragrafo p ON p.secao = s.id JOIN biblio_ouvido o ON o.paragrafo = p.id
            JOIN janela j ON j.id = o.janela GROUP BY j.chave ORDER BY 4, 2""", (tid,)).fetchall():
        gid, nome, dur = _gravacao(con, chave)
        if gid:
            out.append({"gid": gid, "nome": nome, "duracao_s": dur, "inicio": ini, "paragrafos": n})
    return out


def rotas(con):
    r = APIRouter()
    r.get("/api/matriz")(lambda: visao(con))
    r.get("/api/matriz/obra/{obra_}")(lambda obra_: obra(con, obra_))
    r.get("/api/biblio/secao/{sid}")(lambda sid: secao(con, int(sid)))
    r.get("/api/topico/{tid}/secoes")(lambda tid: secoes_do_topico(con, int(tid)))
    r.get("/api/topico/{tid}/ouvir")(lambda tid: ouvir_topico(con, int(tid)))
    return r
