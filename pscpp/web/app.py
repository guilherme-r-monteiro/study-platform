"""API e páginas da plataforma (FastAPI). Rode com:  .venv\\Scripts\\python.exe -m pscpp servidor"""
import datetime
import json
import os
import re
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.gzip import GZipMiddleware

from .. import agenda, config, db, desempenho, indice, questoes
from .. import atividade, gravar, matriz, remoto

ESTATICO = Path(__file__).with_name("static")
_CORES = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7}


def criar_app(caminho_db=None, transcrever=False, caminho_indice=None):
    """`transcrever`: liga a transcrição automática em segundo plano (só o servidor de verdade; testes não)."""
    import contextlib
    from ..transcritor import Transcritor
    tr = Transcritor(caminho_db)

    @contextlib.asynccontextmanager
    async def ciclo(_app):
        if transcrever:
            tr.iniciar()
        yield
        tr.encerrar()

    app = FastAPI(title="PSCPP", docs_url="/api/docs", lifespan=ciclo)
    app.add_middleware(GZipMiddleware, minimum_size=1500)

    @app.middleware("http")
    async def sem_cache_velho(request, call_next):
        # o navegador revalida (ETag) a cada carga: mudança em app.js/app.css aparece sem Ctrl+F5
        resp = await call_next(request)
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            resp.headers["Cache-Control"] = "no-cache"
        return resp
    con = db.PorThread(caminho_db)  # uma conexão por thread do pool (ver db.PorThread)
    app.include_router(remoto.rotas(con))  # transcrição remota em GPU (pscpp/remoto.py)
    app.include_router(matriz.rotas(con))  # matriz de maturidade e leitor da bibliografia (pscpp/matriz.py)
    app.include_router(atividade.rotas(con))  # diário de estudo por seção (pscpp/atividade.py)
    app.include_router(gravar.rotas(con))  # gravar pelo leitor em cima da seção (pscpp/gravar.py)
    _ix = {}

    def ix():
        """Índice de busca (livros + gravações), aberto na primeira vez que precisa."""
        if "c" not in _ix:
            _ix["c"] = indice.conectar(caminho_indice)
        return _ix["c"]

    def passagem(tid):
        try:
            r = ix().execute("SELECT codigo, pagina, rotulo, texto FROM trechos WHERE id = ?", (tid,)).fetchone()
        except Exception:
            r = None
        return {"obra": r[0], "pagina": r[1], "rotulo": r[2], "texto": r[3]} if r else None
    cat = {c["codigo"]: c for c in json.load(open(config.CATALOGO, encoding="utf-8"))}

    def materia(obra):
        m = re.match(r"(I|II|III|IV|V|VI|VII)\b", (cat.get(obra) or {}).get("materia_2A") or "")
        return m.group(1) if m else None

    def resumo_topico(t):
        return {k: t.get(k) for k in ("id", "titulo", "obra", "capitulo", "giro_total", "ultimo_total", "acerto",
                                      "acertos", "n", "acerto_fonte", "peso", "intervalo", "previsto", "dias_desde",
                                      "atraso", "prioridade", "vencido", "minutos", "tipo", "recall", "avaliacao", "fator",
                                      "delta", "esperado", "motivo", "lacuna", "p_turma", "giros_livres")} | {
            "materia": materia(t.get("obra")), "tem_pdf": bool((cat.get(t.get("obra")) or {}).get("arquivo"))}

    # ------------------------------------------------------------------ Hoje / Planejamento
    @app.get("/api/hoje")
    def hoje(fonte: str = "todas"):
        r = agenda.calcular(con, fonte=fonte)
        T = r["topicos"]
        dia0 = r["plano"][r["hoje"]]["agendados"]
        ids_hoje = [a["topico"] for a in dia0]
        venc = sorted((t for t in T.values() if t["vencido"] and t["id"] not in ids_hoje),
                      key=lambda t: -t["prioridade"])
        amanha = (datetime.date.fromisoformat(r["hoje"]) + agenda.DIA).isoformat()
        semana_ini = (datetime.date.fromisoformat(r["hoje"]) - datetime.timedelta(days=6)).isoformat()
        seg = con.execute("SELECT COALESCE(SUM(segundos), 0) FROM sessao_estudo WHERE inicio >= ?", (semana_ini,)).fetchone()[0]
        g30 = _acerto_periodo(con, 30)
        # giros fechados por estudo fora do plano (pscpp/atividade.py) nos últimos 7 dias: o tópico saiu da fila
        livres = sorted(({**resumo_topico(t), "livre": max(t["giros_livres"])} for t in T.values()
                         if t.get("giros_livres") and max(t["giros_livres"]) >= semana_ini), key=lambda x: x["livre"], reverse=True)
        return {"livres": livres, "hoje": r["hoje"], "dias_prova": r["dias_prova"], "capacidade": r["capacidade"],
                "acerto_geral": desempenho.no(con, "geral", "curso")["acerto"], "acerto_30d": g30,
                "hoje_itens": [resumo_topico(T[i]) for i in ids_hoje],
                "vencidos": [resumo_topico(t) for t in venc],
                "amanha": [resumo_topico(T[a["topico"]]) for a in r["plano"].get(amanha, {}).get("agendados", [])],
                "segundos_semana": seg}

    @app.get("/api/planejamento")
    def planejamento(capacidade: int | None = None, dias: int = 60, detalhe: int = 14):
        """Projeção da fila de giros. `capacidade`: simulação de outro ritmo (não grava a agenda)."""
        dias = max(14, min(120, dias))
        cap = None if capacidade is None else max(1, min(60, capacidade))
        r = agenda.calcular(con, dias=dias, cap=cap)
        T = r["topicos"]
        saida = []
        for k, (d, v) in enumerate(r["plano"].items()):
            ag = v["agendados"]
            x = {"dia": d, "fila": v["vencidos"], "feitos": len(ag), "resta": v["vencidos"] - len(ag),
                 "minutos": round(sum(T[a["topico"]].get("minutos") or 0 for a in ag))}
            if k < detalhe:
                x["itens"] = [dict(resumo_topico(T[a["topico"]]), giro=a["giro"], desde=a["vencido_desde"]) for a in ag]
            saida.append(x)
        zera = next((x["dia"] for x in saida if x["resta"] == 0), None)
        return {"hoje": r["hoje"], "capacidade": r["capacidade"], "capacidade_media": agenda.capacidade(con, datetime.date.fromisoformat(r["hoje"])),
                "dias_prova": r["dias_prova"], "simulacao": cap is not None, "zera_em": zera, "dias": saida}

    # ------------------------------------------------------------------ Tópico / Sessão de estudo
    @app.get("/api/topicos/{tid}")
    def topico(tid: int):
        r = agenda.calcular(con)
        t = r["topicos"].get(tid)
        if not t:
            raise HTTPException(404, "tópico não encontrado")
        onde = "q.obra = ? AND COALESCE(q.secao, '') = ?" if t["acerto_fonte"] == "capitulo" else "q.obra = ?"
        args = (t["obra"], t["capitulo"]) if t["acerto_fonte"] == "capitulo" else (t["obra"],)
        qs = desempenho.questoes_do_no(con, onde, args, "todas")
        ia_novas = [x["id"] for x in db.linhas(con, f"""SELECT q.id FROM questao q WHERE q.origem = 'IA' AND {onde}
                    AND NOT EXISTS (SELECT 1 FROM resposta r WHERE r.questao = q.id)""", args)]
        sess = db.linhas(con, "SELECT * FROM sessao_estudo WHERE topico = ? ORDER BY inicio DESC", (tid,))
        serie = desempenho.serie(con, onde, args)
        pdf = (cat.get(t["obra"]) or {}).get("arquivo")
        return {"topico": resumo_topico(t), "questoes": qs, "ia_novas": ia_novas, "sessoes": sess, "serie": serie,
                "tem_pdf": bool(pdf)}

    @app.get("/api/info")
    def info():
        return {"dias_prova": (datetime.date.fromisoformat(config.obter(con, "data_prova")) - config.hoje()).days}

    @app.get("/api/topicos/{tid}/pratica")
    def pratica(tid: int, n: int = 10, excluir: str = ""):
        t = next((x for x in agenda.estado_topicos(con)[0] if x["id"] == tid), None)
        if not t:
            raise HTTPException(404, "tópico não encontrado")
        onde = "q.obra = ? AND COALESCE(q.secao, '') = ?" if t["acerto_fonte"] == "capitulo" else "q.obra = ?"
        args = (t["obra"], t["capitulo"]) if t["acerto_fonte"] == "capitulo" else (t["obra"],)
        sel = questoes.selecionar_pratica(con, onde, args, max(1, min(n, 30)), [x for x in excluir.split(",") if x])
        return {"questoes": sel}

    @app.post("/api/sessoes")
    def iniciar_sessao(dados: dict = Body(...)):
        """Idempotente: se já há sessão aberta hoje para o tópico (outra aba, duplo clique), devolve a mesma.
        Sessões abertas de outros tópicos (aba fechada sem Encerrar) são fechadas sem tempo registrado."""
        agora = datetime.datetime.now().isoformat(timespec="seconds")
        topico = dados.get("topico")
        aberta = con.execute("SELECT id, inicio FROM sessao_estudo WHERE topico IS ? AND fim IS NULL AND inicio >= ? "
                             "ORDER BY id DESC", (topico, agora[:10])).fetchone()
        con.execute("UPDATE sessao_estudo SET fim = inicio WHERE fim IS NULL AND id IS NOT ?", (aberta and aberta[0],))
        if aberta:
            con.commit()
            return {"id": aberta[0], "inicio": aberta[1], "reaberta": True}
        cur = con.execute("INSERT INTO sessao_estudo(topico, inicio) VALUES(?, ?)", (topico, agora))
        con.commit()
        return {"id": cur.lastrowid, "inicio": agora}

    @app.post("/api/sessoes/{sid}/fim")
    def encerrar_sessao(sid: int, dados: dict = Body(...)):
        s = con.execute("SELECT * FROM sessao_estudo WHERE id = ?", (sid,)).fetchone()
        if not s:
            raise HTTPException(404, "sessão não encontrada")
        agora = datetime.datetime.now()
        concluiu = 1 if dados.get("concluir_giro") else 0
        recall, aval = dados.get("recall"), dados.get("avaliacao")
        if concluiu and (recall not in (0.2, 0.4, 0.6, 0.8, 1.0) or aval not in ("dificil", "bom", "facil")):
            raise HTTPException(400, "informe o recall (0,2 a 1,0) e a avaliação do giro")
        con.execute("UPDATE sessao_estudo SET fim = ?, segundos = ?, concluiu_giro = ? WHERE id = ?",
                    (agora.isoformat(timespec="seconds"), int(dados.get("segundos") or 0), concluiu, sid))
        ja = con.execute("SELECT 1 FROM giro_evento WHERE topico = ? AND data = ?",
                         (s["topico"], agora.date().isoformat())).fetchone()
        if concluiu and s["topico"] and not ja:  # um giro por tópico por dia
            con.execute("INSERT INTO giro_evento(topico, data, sessao, criado_em, recall, avaliacao) VALUES(?, ?, ?, ?, ?, ?)",
                        (s["topico"], agora.date().isoformat(), sid, agora.isoformat(timespec="seconds"), recall, aval))
        con.commit()
        return {"ok": True}

    @app.post("/api/abrir-pdf")
    def abrir_pdf(dados: dict = Body(...)):
        c = cat.get(dados.get("obra"))
        if not c or not c.get("arquivo"):
            raise HTTPException(404, "obra sem PDF no catálogo")
        f = (config.PILOT / c["arquivo"]).resolve()
        if not f.is_file():
            raise HTTPException(404, f"arquivo não encontrado: {c['arquivo']}")
        os.startfile(str(f))  # leitor de PDF padrão do Windows
        return {"ok": True, "arquivo": c["arquivo"]}

    # ------------------------------------------------------------------ Simulados
    @app.get("/api/simulados")
    def simulados(origem: str = "todas"):
        out = []
        tentativas = {}
        for s in db.linhas(con, "SELECT id, ref, questoes, inicio FROM sessao WHERE tipo = 'simulado' ORDER BY id"):
            ac = con.execute("SELECT COUNT(*), SUM(acerto) FROM resposta WHERE sessao = ?", (s["id"],)).fetchone()
            tentativas.setdefault(s["ref"], []).append({"data": s["inicio"], "n": ac[0], "acertos": ac[1] or 0})
        if origem in ("todas", "ia"):
            for num, n in con.execute("SELECT simulado, COUNT(*) FROM pratica_questao GROUP BY simulado ORDER BY simulado DESC"):
                d = json.loads(con.execute("SELECT dados FROM pratica_questao WHERE simulado = ? LIMIT 1", (num,)).fetchone()[0])
                ref = f"IA-{num:03d}"
                obras = sorted({r[0] for r in con.execute(
                    "SELECT q.obra FROM pratica_questao p JOIN questao q ON q.id = p.id WHERE p.simulado = ?", (num,))})
                out.append({"ref": ref, "origem": "IA", "conteudo": d.get("restricao") or ", ".join(obras), "n": n,
                            "tentativas": tentativas.get(ref, []), "planilha": None})
        if origem in ("todas", "curso"):
            for num, n, ac, nr in con.execute("""SELECT q.simulado, COUNT(DISTINCT q.id), SUM(r.acerto), COUNT(r.id)
                    FROM questao q LEFT JOIN resposta r ON r.questao = q.id AND r.origem = 'planilha'
                    WHERE q.origem = 'SP' GROUP BY q.simulado ORDER BY q.simulado DESC"""):
                ref = f"SP-{num}"
                out.append({"ref": ref, "origem": "SP", "conteudo": "Geral", "n": n, "tentativas": tentativas.get(ref, []),
                            "planilha": {"n": nr, "acertos": ac} if nr else None})
        return {"simulados": out}

    @app.get("/api/resolver")
    def resolver(ref: str = "", ids: str = ""):
        lista = [i for i in ids.split(",") if i] if ids else questoes.ids_do_simulado(con, ref)
        if not lista:
            raise HTTPException(404, "nenhuma questão")
        return {"ref": ref or "avulsas", "questoes": questoes.carregar(con, lista)}

    @app.post("/api/respostas")
    def responder(dados: dict = Body(...)):
        if not dados.get("respostas"):
            raise HTTPException(400, "sem respostas")
        tipo, ref, titulo = dados.get("tipo", "simulado"), dados.get("ref", "avulsas"), dados.get("titulo")
        if not titulo and tipo == "topico" and ref.startswith("T") and ref[1:].isdigit():
            r = con.execute("SELECT titulo FROM giro_topico WHERE id = ?", (int(ref[1:]),)).fetchone()
            titulo = r[0] if r else None
        return questoes.registrar(con, tipo, ref, dados.get("modo", "prova"), dados["respostas"], titulo, dados.get("sessao"))

    # ------------------------------------------------------------------ Desempenho
    @app.get("/api/desempenho")
    def desemp(no: str = "geral", fonte: str = "todas", pai: str = "", modo: str = "edital"):
        try:
            return desempenho.no(con, no, fonte, pai or None, "bib" if modo == "bib" else "edital")
        except ValueError:
            raise HTTPException(400, "nó inválido")

    @app.get("/api/mapa-calor")
    def mapa(fonte: str = "todas"):
        return desempenho.mapa_calor(con, fonte)

    @app.get("/api/questao/{qid}")
    def questao(qid: str):
        q = desempenho.questao(con, qid)
        if not q:
            raise HTTPException(404, "questão não encontrada")
        return q

    @app.post("/api/questao/{qid}/contestar")
    def contestar(qid: str, dados: dict = Body(...)):
        texto = (dados.get("texto") or "").strip()
        if not texto:
            raise HTTPException(400, "escreva o motivo")
        if not con.execute("SELECT 1 FROM questao WHERE id = ?", (qid,)).fetchone():
            raise HTTPException(404, "questão não encontrada")
        agora = datetime.datetime.now().isoformat(timespec="seconds")  # hora local, como as respostas
        con.execute("INSERT OR IGNORE INTO questao_invalida(questao, desde) VALUES(?, ?)", (qid, agora))
        con.execute("INSERT INTO questao_feedback(questao, texto, criado_em) VALUES(?, ?, ?)", (qid, texto, agora))
        con.commit()
        return {"ok": True}

    @app.post("/api/questao/{qid}/revalidar")
    def revalidar(qid: str):
        con.execute("DELETE FROM questao_invalida WHERE questao = ?", (qid,))
        con.commit()
        return {"ok": True}

    # ------------------------------------------------------------------ Acervo
    @app.get("/api/acervo")
    def acervo():
        prog = {r["bibliografia"]: r for r in db.linhas(con, "SELECT * FROM obra_progresso")}
        giros = {r["obra"]: r for r in db.linhas(con, """SELECT obra, COUNT(*) topicos, SUM(minutos) minutos,
                 SUM(giro) giros FROM giro_topico WHERE elegivel = 1 GROUP BY obra""")}
        ac = {r["obra"]: r for r in db.linhas(con, """SELECT q.obra, COUNT(*) n, SUM(r.acerto) acertos
                 FROM resposta r JOIN questao q ON q.id = r.questao GROUP BY q.obra""")}
        grav = {r["obra"]: r for r in db.linhas(con, """SELECT t.obra, COUNT(*) arquivos, SUM(g.duracao_s) segundos
                 FROM gravacao g JOIN giro_topico t ON t.id = g.topico GROUP BY t.obra""")}
        obras = []
        for c in cat.values():
            if c["codigo"] in ("TPPM-PT", "COLREG-GUIA"):
                continue
            p = prog.get(int(c["pasta"])) if (c.get("pasta") or "").isdigit() else None
            a = ac.get(c["codigo"]) or {}
            obras.append({"obra": c["codigo"], "nome": desempenho.obra_nome(c["codigo"]), "pasta": c.get("pasta"),
                          "materia": materia(c["codigo"]),
                          "paginas_total": p and p["paginas_total"], "paginas_estudadas": p and p["paginas_estudadas"],
                          "minutos_planilha": (giros.get(c["codigo"]) or {}).get("minutos"),
                          "topicos": (giros.get(c["codigo"]) or {}).get("topicos"),
                          "n": a.get("n"), "acerto": (a["acertos"] / a["n"]) if a.get("n") else None,
                          "gravacoes": (grav.get(c["codigo"]) or {}).get("arquivos"), "tem_pdf": bool(c.get("arquivo"))})
        obras.sort(key=lambda o: (o["materia"] or "Z", -(o["n"] or 0)))
        g = con.execute("""SELECT COUNT(*), COALESCE(SUM(duracao_s), 0), COALESCE(SUM(bytes), 0),
                           SUM(topico IS NOT NULL), MAX(visto_em) FROM gravacao""").fetchone()
        # a mesma gravação aparece em várias pastas datadas: única = mesmo nome e mesmo tamanho
        u = con.execute("""SELECT COUNT(*), COALESCE(SUM(d), 0) FROM (SELECT MAX(duracao_s) d FROM gravacao
                           GROUP BY lower(nome), bytes)""").fetchone()
        tr = con.execute("""SELECT COUNT(*), COALESCE(SUM(d), 0) FROM (SELECT MAX(g.duracao_s) d FROM transcricao t
                            JOIN gravacao g ON g.caminho = t.caminho GROUP BY lower(g.nome), g.bytes)""").fetchone()
        return {"obras": obras, "gravacoes": {"arquivos": g[0], "segundos": g[1], "bytes": g[2], "ligadas": g[3],
                                              "varrido_em": g[4], "unicas": u[0], "segundos_unicos": u[1],
                                              "transcritas": tr[0], "segundos_transcritos": tr[1]}}

    @app.get("/api/transcricao")
    def transcricao_estado():
        u = con.execute("SELECT COUNT(*), COALESCE(SUM(d), 0) FROM (SELECT MAX(duracao_s) d FROM gravacao GROUP BY lower(nome), bytes)").fetchone()
        t = con.execute("""SELECT COUNT(*), COALESCE(SUM(d), 0) FROM (SELECT MAX(g.duracao_s) d FROM transcricao t
                           JOIN gravacao g ON g.caminho = t.caminho GROUP BY lower(g.nome), g.bytes)""").fetchone()
        return {"ativo": tr.ativo(con), "rodando": tr.rodando(), "ligado": transcrever, "ultimo": tr.ultimo,
                "unicas": u[0], "segundos": u[1], "transcritas": t[0], "segundos_transcritos": t[1]}

    @app.post("/api/transcricao")
    def transcricao_ativar(dados: dict = Body(...)):
        con.execute("INSERT OR REPLACE INTO parametro(chave, valor, alterado_em) VALUES('transcricao_auto', ?, ?)",
                    (json.dumps(bool(dados.get("ativo"))), datetime.datetime.now().isoformat(timespec="seconds")))
        con.commit()
        return transcricao_estado()

    @app.get("/api/topicos/{tid}/gravacoes")
    def gravacoes_topico(tid: int):
        """Gravações do tópico (nº no nome) e da obra (mapas mentais, revisões), uma por grupo de cópias."""
        t = con.execute("SELECT obra FROM giro_topico WHERE id = ?", (tid,)).fetchone()
        if not t:
            raise HTTPException(404, "tópico não encontrado")
        rows = db.linhas(con, """
            SELECT MAX(g.rowid) id, g.nome, MAX(g.duracao_s) duracao_s, g.vinculo, MAX(g.slide) slide, g.topico,
                   MAX(EXISTS(SELECT 1 FROM transcricao x WHERE x.caminho = g.caminho)) transcrita
            FROM gravacao g
            WHERE g.topico = ? OR (g.topico IS NULL AND g.obra IS NOT NULL AND g.obra = ?)
            GROUP BY lower(g.nome), g.bytes
            ORDER BY g.topico IS NULL, g.vinculo, g.nome""", (tid, t["obra"]))
        return {"topico": [r for r in rows if r["topico"] == tid], "obra": [r for r in rows if r["topico"] != tid],
                "obra_codigo": t["obra"]}

    def _gravacao(gid):
        g = con.execute("SELECT caminho, nome, bytes FROM gravacao WHERE rowid = ?", (gid,)).fetchone()
        if not g:
            raise HTTPException(404, "gravação não encontrada")
        return g

    @app.get("/api/gravacoes/{gid}/audio")
    def gravacao_audio(gid: int):
        g = _gravacao(gid)  # só caminhos que vieram da varredura das pastas
        if not os.path.exists(g["caminho"]):
            raise HTTPException(404, "arquivo fora do lugar")
        tipos = {".m4a": "audio/mp4", ".mp3": "audio/mpeg", ".wav": "audio/wav", ".aac": "audio/aac", ".ogg": "audio/ogg",
                 ".webm": "audio/webm"}
        return FileResponse(g["caminho"], media_type=tipos.get(Path(g["caminho"]).suffix.lower(), "application/octet-stream"))

    @app.get("/api/gravacoes/{gid}/transcricao")
    def gravacao_transcricao(gid: int):
        g = _gravacao(gid)
        t = con.execute("""SELECT t.texto, t.segmentos, t.modelo FROM transcricao t JOIN gravacao o ON o.caminho = t.caminho
                           WHERE lower(o.nome) = lower(?) AND o.bytes = ? LIMIT 1""", (g["nome"], g["bytes"])).fetchone()
        if not t:
            return {"texto": None, "segmentos": []}
        return {"texto": t["texto"], "segmentos": json.loads(t["segmentos"] or "[]"), "modelo": t["modelo"]}

    @app.get("/api/gravacoes")
    def gravacoes(topico: int | None = None, limite: int = 200):
        if topico:
            rows = db.linhas(con, """SELECT g.*, t.texto IS NOT NULL transcrita FROM gravacao g
                     LEFT JOIN transcricao t ON t.caminho = g.caminho WHERE g.topico = ? ORDER BY g.nome""", (topico,))
        else:
            rows = db.linhas(con, """SELECT g.*, t.texto IS NOT NULL transcrita, gt.titulo topico_titulo FROM gravacao g
                     LEFT JOIN transcricao t ON t.caminho = g.caminho LEFT JOIN giro_topico gt ON gt.id = g.topico
                     ORDER BY g.mtime DESC LIMIT ?""", (limite,))
        return {"gravacoes": rows}

    # ------------------------------------------------------------------ Gravações × bibliografia (R2)
    from .. import cobertura as cob

    @app.get("/api/cobertura")
    def cobertura_api(obra: str = "", capitulo: str = ""):
        """Bibliografia × gravações: sem obra, todas as obras (peso na prova, % coberto, transcritas) e as lacunas
        mais cobradas; com obra, os capítulos e as divergências; com obra e capítulo, as páginas."""
        if not obra:
            r = cob.bibliografia(con, ix())
            for o in r["obras"] + r["lacunas"]:
                o["nome"] = desempenho.obra_nome(o["obra"])
            return r
        if capitulo:
            return {"obra": obra, "capitulo": capitulo, "paginas": cob.paginas(con, obra, capitulo)}
        return {"obra": obra, "nome": desempenho.obra_nome(obra), "capitulos": cob.capitulos(con, obra),
                "divergencias": cob.lista_divergencias(con, obra)}

    def par_calibracao():
        p = cob.proximo_par(con)
        if not p:
            return None
        j = con.execute("""SELECT j.id, j.inicio, j.fim, j.texto, u.gid, u.nome FROM janela j
                           JOIN gravacao_unica u ON u.chave = j.chave WHERE j.id = ?""", (p[0],)).fetchone()
        return {"janela": dict(j), "trecho": p[1], "cosseno": p[2], "passagem": passagem(p[1])}

    @app.get("/api/calibracao")
    def calibracao():
        c = cob.calibrar(con) if con.execute("SELECT COUNT(*) FROM trecho_fonte_aval").fetchone()[0] else             {"n": 0, "limite": cob.limite(con), "acuracia": None, "calibrado": False}
        return dict(c, alvo=cob.ALVO_CALIBRACAO, par=par_calibracao())

    @app.post("/api/calibracao")
    def calibracao_avaliar(dados: dict = Body(...)):
        if dados.get("ok") not in (0, 1, True, False):
            raise HTTPException(400, "ok = 1 ou 0")
        con.execute("INSERT OR REPLACE INTO trecho_fonte_aval(janela, trecho, ok, em) VALUES (?,?,?,?)",
                    (int(dados["janela"]), int(dados["trecho"]), int(bool(dados["ok"])),
                     datetime.datetime.now().isoformat(timespec="seconds")))
        con.commit()
        return calibracao()

    # ------------------------------------------------------------------ Gravação × questões (R3)
    from .. import ligacao

    @app.get("/api/questao/{qid}/trechos")
    def questao_trechos(qid: str):
        """Janelas de gravação que respondem a questão (para "ouvir o trecho" na correção)."""
        return {"trechos": ligacao.trechos_da_questao(con, qid)}

    def onde_topico(tid):
        t = next((x for x in agenda.estado_topicos(con)[0] if x["id"] == tid), None)
        if not t:
            raise HTTPException(404, "tópico não encontrado")
        if t["acerto_fonte"] == "capitulo":
            return t, "q.obra = ? AND COALESCE(q.secao, '') = ?", (t["obra"], t["capitulo"])
        return t, "q.obra = ?", (t["obra"],)

    @app.get("/api/topicos/{tid}/cobertura")
    def topico_cobertura(tid: int):
        _, onde, args = onde_topico(tid)
        return ligacao.cobertura_topico(con, tid, onde, args)

    # ------------------------------------------------------------------ Revisão em cards (R4/R5)
    from .. import revisao

    def card_audio(cid):
        r = con.execute("""SELECT c.id card, tr.id trecho, tr.inicio, tr.fim, tr.frente_tipo, tr.frente, tr.obra, tr.capitulo,
                                  tr.pagina, tr.rotulo, u.gid, u.nome FROM card c JOIN trecho tr ON tr.id = c.trecho
                           JOIN gravacao_unica u ON u.chave = tr.chave WHERE c.id = ?""", (cid,)).fetchone()
        if not r:
            return None
        d = dict(r)
        if d["frente_tipo"] == "questao":
            q = questoes.carregar(con, [d["frente"]])
            d["questao"] = q[0] if q else None
        return d

    def sessao_cards(sel, ref, titulo):
        agora_ = datetime.datetime.now().isoformat(timespec="seconds")
        sid = con.execute("INSERT INTO sessao(tipo, ref, titulo, modo, questoes, inicio, fim) VALUES ('revisao_card', ?, ?, 'revisao', '[]', ?, ?)",
                          (ref, titulo, agora_, agora_)).lastrowid
        con.commit()
        qs = {q["id"]: q for q in questoes.carregar(con, [c["ref"] for c in sel if c["tipo"] != "AUDIO"])}
        out = []
        for c in sel:
            if c["tipo"] == "AUDIO":
                a = card_audio(c["card"])
                if a:
                    out.append(dict(c, audio=a))
            elif c["ref"] in qs:
                out.append(dict(c, questao=qs[c["ref"]]))
        return sid, out

    @app.get("/api/topicos/{tid}/revisao")
    def revisao_topico(tid: int, n: int = 15):
        t, onde, args = onde_topico(tid)
        sel = revisao.montar(con, tid, onde, args, max(1, min(n, 40)))
        sid, out = sessao_cards(sel, f"T{tid}", t["titulo"])
        n_audio = con.execute("SELECT COUNT(*) FROM card WHERE tipo = 'AUDIO' AND ativo = 1 AND topico = ?", (tid,)).fetchone()[0]
        return {"sessao": sid, "cards": out, "audio_topico": n_audio, "recall": revisao.recall_sugerido(con, tid)}

    @app.get("/api/biblio/revisao")
    def revisao_biblio(secao: int | None = None, capitulo: int | None = None, n: int = 15):
        """Revisão de um trecho da bibliografia: ?secao=ID, ou ?capitulo=ID (o capítulo da seção ID)."""
        s = con.execute("SELECT id, obra, arquivo, capitulo, titulo FROM biblio_secao WHERE id = ?", (secao or capitulo,)).fetchone()
        if not s:
            raise HTTPException(404, "seção não existe")
        if capitulo:
            sids = [r[0] for r in con.execute("SELECT id FROM biblio_secao WHERE obra = ? AND COALESCE(capitulo, '') = ?",
                                               (s["obra"], s["capitulo"] or ""))]
            ref, titulo = f"C{s['id']}", f"{s['obra']} · {s['capitulo'] or '—'}"
        else:
            sids, ref, titulo = [s["id"]], f"S{s['id']}", s["titulo"]
        cs = revisao.candidatos_secoes(con, sids)
        sel = revisao.montar(con, None, None, None, max(1, min(n, 40)), cs=cs)
        sid, out = sessao_cards(sel, ref, titulo)
        return {"sessao": sid, "cards": out, "titulo": titulo, "ref": ref, "secoes": len(sids),
                "recall": revisao.recall_sugerido(con, None)}

    @app.get("/api/cards/{cid}/verso")
    def card_verso(cid: int):
        a = card_audio(cid)
        if not a:
            raise HTTPException(404, "card de áudio não encontrado")
        tr = con.execute("SELECT texto, livro_trecho, cosseno_livro, questoes FROM trecho WHERE id = ?", (a["trecho"],)).fetchone()
        a["texto"] = tr["texto"]
        a["passagem"] = passagem(tr["livro_trecho"]) if tr["livro_trecho"] and (tr["cosseno_livro"] or 0) >= cob.limite(con) else None
        if a.get("questao"):
            a["gabarito"] = questoes.gabarito(con, a["frente"])
        return a

    @app.post("/api/cards/{cid}/revisar")
    def card_revisar(cid: int, dados: dict = Body(...)):
        c = con.execute("SELECT topico FROM card WHERE id = ?", (cid,)).fetchone()
        if not c:
            raise HTTPException(404, "card não encontrado")
        try:
            nota = int(dados.get("nota"))
            r = revisao.revisar(con, cid, nota, dados.get("segundos"), dados.get("sessao"), dados.get("topico") or c["topico"])
        except (TypeError, ValueError):
            raise HTTPException(400, "nota 1 a 4")
        return dict(r, recall=revisao.recall_sugerido(con, dados.get("topico") or c["topico"]))

    @app.get("/api/topicos/{tid}/recall-sugerido")
    def recall_sugerido(tid: int):
        return revisao.recall_sugerido(con, tid)

    # ------------------------------------------------------------------ páginas
    app.mount("/static", StaticFiles(directory=ESTATICO), name="static")

    @app.get("/")
    def index():
        return FileResponse(ESTATICO / "index.html")

    return app


def _acerto_periodo(con, dias):
    """Acerto das respostas na plataforma nos últimos N dias e, se não houver, nos últimos 10 simulados do curso."""
    ini = (datetime.datetime.now() - datetime.timedelta(days=dias)).isoformat()
    r = con.execute("SELECT COUNT(*), SUM(acerto) FROM resposta WHERE origem = 'web' AND data >= ?", (ini,)).fetchone()
    ult = con.execute("""SELECT COUNT(*), SUM(r.acerto) FROM resposta r JOIN questao q ON q.id = r.questao
                         WHERE r.origem = 'planilha' AND q.simulado > (SELECT MAX(simulado) - 10 FROM questao WHERE origem = 'SP')""").fetchone()
    return {"web_n": r[0], "web_acerto": (r[1] / r[0]) if r[0] else None,
            "ult10_n": ult[0], "ult10_acerto": (ult[1] / ult[0]) if ult[0] else None}
