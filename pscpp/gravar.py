"""Gravar pelo leitor, em cima de uma seção da bibliografia (docs/plataforma/MODELO_dados.md).

O áudio vai para `pasta_gravacoes_leitor` (dentro das pastas de áudio, então a varredura o mantém), entra em
`gravacao` (fila de transcrição, na frente) e em `gravacao_secao` (ligação direta com a seção). A seção conta como
gravada na hora; a transcrição depois confirma parágrafo a parágrafo (pscpp/nivel2.py). Regravar cria uma versão
nova e desativa a anterior; nenhum arquivo é apagado.

    POST /api/biblio/secao/{id}/gravacao   corpo = áudio (audio/webm, audio/mp4…); X-Duracao: segundos; ?t=tópico
"""
import datetime
import os
import re
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from . import config

EXT = {"audio/webm": ".webm", "audio/ogg": ".ogg", "audio/mp4": ".m4a", "audio/mpeg": ".mp3", "audio/wav": ".wav",
       "audio/x-m4a": ".m4a", "audio/aac": ".aac"}
MAX_BYTES = 300 * 1024 * 1024


def pasta(con):
    return Path(config.obter(con, "pasta_gravacoes_leitor"))


def _nome(texto):
    t = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", texto or "")
    return re.sub(r"\s+", " ", t).strip()[:70] or "secao"


def atualizar_gravado(con, sid=None):
    """gravado da seção = tudo, se há gravação ativa feita no leitor; senão azul ∪ ouvido (pscpp/nivel2.py)."""
    filtro, args = ("WHERE id = ?", (sid,)) if sid is not None else ("", ())
    con.execute(f"""UPDATE biblio_secao SET gravado = CASE
        WHEN EXISTS (SELECT 1 FROM gravacao_secao g WHERE g.secao = biblio_secao.id AND g.ativa = 1) THEN chars
        ELSE COALESCE((SELECT SUM(CASE WHEN p.id IN (SELECT paragrafo FROM biblio_ouvido)
                                       THEN p.azul + p.cinza + p.preto + p.vermelho + p.roxo ELSE p.azul END)
                       FROM biblio_paragrafo p WHERE p.secao = biblio_secao.id), 0) END {filtro}""", args)


def salvar(con, sid, dados, tipo, segundos=None, topico=None, agora=None):
    s = con.execute("SELECT id, obra, titulo, capitulo FROM biblio_secao WHERE id = ?", (sid,)).fetchone()
    if not s:
        raise HTTPException(404, "seção não existe")
    if not dados:
        raise HTTPException(400, "áudio vazio")
    ext = EXT.get((tipo or "").split(";")[0].strip().lower(), ".webm")
    agora = agora or datetime.datetime.now()
    destino = pasta(con) / _nome(s["obra"])
    destino.mkdir(parents=True, exist_ok=True)
    base = f"{agora:%Y%m%d-%H%M%S} - {_nome(s['obra'])} - {_nome(s['titulo'])}"
    caminho = destino / (base + ext)
    n = 1
    while caminho.exists():  # nunca sobrescreve
        n += 1
        caminho = destino / f"{base} ({n}){ext}"
    caminho.write_bytes(dados)
    st = caminho.stat()
    quando = agora.isoformat(sep=" ", timespec="seconds")
    con.execute("""INSERT INTO gravacao(caminho, pasta, nome, bytes, mtime, duracao_s, topico, visto_em, obra, vinculo)
                   VALUES (?,?,?,?,?,?,?,?,?, 'secao')""",
                (str(caminho), str(caminho.parent), caminho.name, st.st_size, st.st_mtime, segundos, topico, quando,
                 s["obra"]))
    ant = con.execute("SELECT id FROM gravacao_secao WHERE secao = ? AND ativa = 1 ORDER BY id DESC LIMIT 1",
                      (sid,)).fetchone()
    con.execute("UPDATE gravacao_secao SET ativa = 0 WHERE secao = ? AND ativa = 1", (sid,))
    gs = con.execute("""INSERT INTO gravacao_secao(caminho, secao, obra, titulo_secao, topico, criado_em, segundos,
                        substitui, ativa) VALUES (?,?,?,?,?,?,?,?,1)""",
                     (str(caminho), sid, s["obra"], s["titulo"], topico, quando, segundos, ant[0] if ant else None)).lastrowid
    atualizar_gravado(con, sid)
    con.commit()
    gid = con.execute("SELECT rowid FROM gravacao WHERE caminho = ?", (str(caminho),)).fetchone()[0]
    return {"id": gs, "gid": gid, "arquivo": caminho.name, "substitui": ant[0] if ant else None}


def da_secao(con, sid):
    """Versões gravadas no leitor para a seção (a ativa primeiro), com o gid para tocar."""
    return [dict(r) for r in con.execute("""
        SELECT gs.id, gs.criado_em, gs.segundos, gs.ativa, g.rowid gid, g.nome,
               EXISTS (SELECT 1 FROM transcricao t WHERE t.caminho = gs.caminho) transcrita
        FROM gravacao_secao gs LEFT JOIN gravacao g ON g.caminho = gs.caminho
        WHERE gs.secao = ? ORDER BY gs.ativa DESC, gs.id DESC""", (sid,))]


def rotas(con):
    r = APIRouter()

    @r.post("/api/biblio/secao/{sid}/gravacao")
    async def receber(sid: int, request: Request, t: int | None = None):
        dados = await request.body()
        if len(dados) > MAX_BYTES:
            raise HTTPException(413, "áudio grande demais")
        try:
            seg = float(request.headers.get("x-duracao") or 0) or None
        except ValueError:
            seg = None
        return salvar(con, sid, dados, request.headers.get("content-type"), seg, t)

    r.get("/api/biblio/secao/{sid}/gravacoes")(lambda sid: da_secao(con, int(sid)))
    return r
