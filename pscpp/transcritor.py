"""Transcrição automática em segundo plano, enquanto a plataforma está aberta.

Um processo separado (`python -m pscpp.audio transcrever`), com prioridade baixa e poucos núcleos, roda em lotes
de 15 minutos; entre os lotes a varredura das pastas pega gravações novas. Fila: tópicos da agenda primeiro
(pscpp.audio.pendentes). Pausa/retoma pelo parâmetro `transcricao_auto` (botão no Acervo). A transcrição é feita
pelo faster-whisper, nunca pelo Claude.

Depois de cada lote (e uma vez ao abrir), `python -m pscpp.trechos atualizar` leva as transcrições novas para o índice
de busca, liga aos livros e às questões e monta os cards de áudio (roadmap R1–R4), também em prioridade baixa."""
import datetime
import os
import subprocess
import sys
import threading
import time

from . import audio, config, db

LOTE_MIN = 15
ESPERA_SEM_FILA = 1800


class Transcritor:
    def __init__(self, caminho_db=None):
        self.caminho_db = str(caminho_db or config.DB)
        self.proc = None
        self.ultimo = None
        self.ultimo_trechos = None
        self.parar = threading.Event()
        self.thread = None
        self.proc_trechos = None

    def ativo(self, con):
        return bool(config.obter(con, "transcricao_auto"))

    def rodando(self):
        return self.proc is not None and self.proc.poll() is None

    def iniciar(self):
        if not self.thread:
            self.thread = threading.Thread(target=self._laco, name="transcritor", daemon=True)
            self.thread.start()

    def encerrar(self):
        self.parar.set()
        self._matar()
        if self.proc_trechos is not None and self.proc_trechos.poll() is None:
            self.proc_trechos.kill()

    def _matar(self):
        if self.rodando():
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def _rodar(self, args):
        env = dict(os.environ, PSCPP_DB=self.caminho_db, PYTHONIOENCODING="utf-8")
        flags = 0x00004000 | 0x08000000 if os.name == "nt" else 0  # BELOW_NORMAL_PRIORITY + CREATE_NO_WINDOW
        return subprocess.Popen([sys.executable, "-m", *args], cwd=config.BASE, env=env, creationflags=flags,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")

    def trechos(self):
        """Etapas R1–R4 para as transcrições novas (processo separado; espera terminar)."""
        p = self._rodar(["pscpp.trechos", "atualizar"])
        self.proc_trechos = p
        try:
            saida, _ = p.communicate(timeout=3 * 3600)
        except subprocess.TimeoutExpired:
            p.kill()
            saida = "tempo esgotado"
        linhas = (saida or "").strip().splitlines()
        self.ultimo_trechos = f"{datetime.datetime.now():%d/%m %H:%M} · " + (linhas[-1] if linhas else f"código {p.returncode}")
        self.proc_trechos = None

    def _laco(self):
        con = db.conectar(self.caminho_db)
        varrido = 0.0
        if not self.parar.is_set():
            self.trechos()
        while not self.parar.is_set():
            if not self.ativo(con):
                self.parar.wait(10)
                continue
            if time.monotonic() - varrido > 6 * 3600:
                try:
                    audio.varrer(con)
                except Exception as e:  # pasta fora do ar: tenta de novo depois
                    self.ultimo = f"varredura falhou: {e}"
                varrido = time.monotonic()
            if not audio.pendentes(con):
                self.parar.wait(ESPERA_SEM_FILA)
                continue
            self.proc = self._rodar(["pscpp.audio", "transcrever", "--max-minutos", str(LOTE_MIN)])
            while self.proc.poll() is None and not self.parar.is_set():
                if not self.ativo(con):
                    self._matar()
                    break
                self.parar.wait(5)
            saida = (self.proc.stdout.read() or "").strip().splitlines() if self.proc.stdout else []
            self.ultimo = f"{datetime.datetime.now():%d/%m %H:%M} · " + (saida[-1] if saida else f"código {self.proc.returncode}")
            self.proc = None
            if not self.parar.is_set():
                self.trechos()
            self.parar.wait(5)
