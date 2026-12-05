"""Conexão com o SQLite e migrações numeradas (pscpp/migracoes/NNN_nome.sql, aplicadas uma única vez cada)."""
import hashlib
import sqlite3
import threading
from pathlib import Path

from . import config

MIGRACOES = Path(__file__).with_name("migracoes")
VISTAS = Path(__file__).with_name("vistas")


def conectar(caminho=None):
    caminho = Path(caminho or config.DB)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(caminho, check_same_thread=False, timeout=60)  # transcritor, jobs e servidor escrevem juntos
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    migrar(con)
    return con


class PorThread:
    """Uma conexão por thread, com a mesma interface de `sqlite3.Connection`. O servidor atende cada requisição
    numa thread do pool; uma conexão só, compartilhada, deixava uma leitura presa e todas as telas passavam a
    ver o banco de horas antes (só o reinício resolvia)."""

    def __init__(self, caminho=None):
        self._caminho = caminho
        self._local = threading.local()
        self._local.con = conectar(caminho)  # migra uma vez, na thread que cria

    def _con(self):
        con = getattr(self._local, "con", None)
        if con is None:
            caminho = Path(self._caminho or config.DB)
            con = self._local.con = sqlite3.connect(caminho, check_same_thread=False, timeout=30)
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA foreign_keys=ON")
        return con

    def __getattr__(self, nome):
        return getattr(self._con(), nome)


def migrar(con):
    con.execute("CREATE TABLE IF NOT EXISTS migracao(nome TEXT PRIMARY KEY, aplicada_em TEXT DEFAULT CURRENT_TIMESTAMP)")
    feitas = {r[0] for r in con.execute("SELECT nome FROM migracao")}
    for f in sorted(MIGRACOES.glob("*.sql")):
        if f.name not in feitas:
            con.executescript(f.read_text(encoding="utf-8"))
            con.execute("INSERT INTO migracao(nome) VALUES (?)", (f.name,))
            con.commit()
    # vistas (pscpp/vistas/*.sql): recriadas quando o arquivo muda, sem migração nova
    for f in sorted(VISTAS.glob("*.sql")):
        sql = f.read_text(encoding="utf-8")
        h = hashlib.sha1(sql.encode("utf-8")).hexdigest()
        r = con.execute("SELECT valor FROM meta WHERE chave = ?", ("vista:" + f.stem,)).fetchone()
        if not r or r[0] != h:
            con.executescript(sql)
            con.execute("INSERT OR REPLACE INTO meta(chave, valor) VALUES (?, ?)", ("vista:" + f.stem, h))
            con.commit()
    # colunas acrescentadas a tabelas antigas (ALTER não tem IF NOT EXISTS no SQLite)
    for tab, col, tipo in [("resposta", "tempo_s", "INTEGER"), ("resposta", "sessao", "INTEGER")]:
        if col not in {r[1] for r in con.execute(f"PRAGMA table_info({tab})")}:
            con.execute(f"ALTER TABLE {tab} ADD COLUMN {col} {tipo}")
    con.commit()


def linhas(con, sql, args=()):
    return [dict(r) for r in con.execute(sql, args)]
