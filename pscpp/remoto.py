"""Transcrição remota: um computador com GPU (na rede Tailscale) pede a próxima gravação da fila, baixa o áudio,
transcreve com o mesmo algoritmo (faster-whisper) e devolve os segmentos. Os áudios e o banco ficam aqui.

Rotas (só na rede Tailscale; a plataforma não abre porta na rede local):
- GET  /api/transcricao/remota/proxima  -> {gid, nome, bytes, duracao_s, restantes} ou {fim: true}
- POST /api/transcricao/remota/{gid}    <- {modelo, idioma, segmentos: [[ini, fim, texto]], segundos}
- GET  /remoto/trabalhador.py · /remoto/instalar.ps1 (o desktop baixa daqui)
"""
from pathlib import Path

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import PlainTextResponse

from . import audio

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def rotas(con):
    r = APIRouter()

    @r.get("/api/transcricao/remota/proxima")
    def proxima(quem: str = "remoto"):
        caminho = audio.reservar_proxima(con, quem)
        if not caminho:
            return {"fim": True, "restantes": 0}
        g = con.execute("SELECT rowid, nome, bytes, duracao_s FROM gravacao WHERE caminho = ?", (caminho,)).fetchone()
        return {"gid": g[0], "nome": g[1], "bytes": g[2], "duracao_s": g[3], "restantes": len(audio.pendentes(con))}

    @r.post("/api/transcricao/remota/{gid}")
    def receber(gid: int, d: dict = Body(...)):
        g = con.execute("SELECT caminho FROM gravacao WHERE rowid = ?", (gid,)).fetchone()
        if not g:
            raise HTTPException(404, "gravação não existe")
        segs = [[round(float(a), 2), round(float(b), 2), str(t).strip()] for a, b, t in d.get("segmentos") or []]
        audio.salvar_transcricao(con, g[0], str(d.get("modelo") or "remoto"), d.get("idioma") or "pt",
                                 segs, float(d.get("segundos") or 0))
        return {"ok": True, "segmentos": len(segs)}

    @r.get("/remoto/{arquivo}", response_class=PlainTextResponse)
    def arquivo(arquivo: str):
        nomes = {"trabalhador.py": "transcritor_gpu.py", "instalar.ps1": "instalar_transcritor_gpu.ps1",
                 "ssh.ps1": "liberar_ssh_desktop.ps1"}
        if arquivo not in nomes:
            raise HTTPException(404)
        return (SCRIPTS / nomes[arquivo]).read_text(encoding="utf-8")

    return r
