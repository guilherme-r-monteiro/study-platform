"""Acesso ao índice de busca (`indice/base.sqlite`): trechos dos livros (FTS5 + vetores) e, desde o R1, as janelas
das gravações (`gravacao_trechos`, tipo='gravacao'), separadas dos livros.

As janelas no índice são chaveadas por (chave da gravação, início), que sai de forma determinística da transcrição:
o banco real e uma cópia de teste produzem as mesmas linhas, então compartilhar o índice não mistura nada.
O modelo de vetores é o mesmo dos livros (multilíngue, local; limite de 128 tokens, por isso uma janela longa vira
pedaços de até 60 palavras e o vetor é a média deles)."""
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

import numpy as np

from . import config

INDICE = Path(os.environ.get("PSCPP_INDICE") or config.BASE / "indice" / "base.sqlite")
MODELO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
PALAVRAS_PEDACO = 60

ESQUEMA = """
CREATE TABLE IF NOT EXISTS gravacao_trechos(chave TEXT NOT NULL, inicio REAL NOT NULL, fim REAL NOT NULL,
    nome TEXT, texto TEXT NOT NULL, vetor BLOB, tipo TEXT NOT NULL DEFAULT 'gravacao', PRIMARY KEY(chave, inicio));
-- FTS com cópia própria do texto (rowid = rowid de gravacao_trechos): apagar uma gravação é um DELETE simples
CREATE VIRTUAL TABLE IF NOT EXISTS gravacao_trechos_fts USING fts5(texto, tokenize='unicode61 remove_diacritics 2');
CREATE TABLE IF NOT EXISTS questao_vetor(questao TEXT PRIMARY KEY, hash TEXT, vetor BLOB);
"""


def conectar(caminho=None):
    con = sqlite3.connect(str(caminho or INDICE), timeout=60, check_same_thread=False)
    con.execute("PRAGMA busy_timeout=60000")
    return con


def preparar(con):
    """Cria as tabelas das gravações no índice (o índice dos livros continua como está)."""
    if con.execute("PRAGMA journal_mode").fetchone()[0].lower() != "wal":
        con.execute("PRAGMA journal_mode=WAL")  # o servidor lê enquanto o job escreve
    con.executescript(ESQUEMA)
    con.commit()


_modelo = None


def modelo():
    global _modelo
    if _modelo is None:
        import truststore
        truststore.inject_into_ssl()
        from fastembed import TextEmbedding
        threads = int(os.environ.get("PSCPP_THREADS") or max(1, (os.cpu_count() or 4) // 4))  # lote à mão: mais threads
        _modelo = TextEmbedding(MODELO, cache_dir=str(config.BASE / "indice" / "modelos"), threads=threads)
    return _modelo


def pedacos(texto, n=PALAVRAS_PEDACO):
    p = texto.split()
    return [" ".join(p[i:i + n]) for i in range(0, max(1, len(p)), n)] or [""]


def vetores(textos, embed=None):
    """Vetor normalizado de cada texto (média dos pedaços de até 60 palavras). `embed`: troca o modelo (testes)."""
    embed = embed or (lambda xs: list(modelo().embed(xs, batch_size=32)))
    partes, dono = [], []
    for i, t in enumerate(textos):
        for p in pedacos(t):
            partes.append(p)
            dono.append(i)
    if not partes:
        return np.zeros((0, 384), dtype=np.float32)
    v = np.asarray(embed(partes), dtype=np.float32)
    out = np.zeros((len(textos), v.shape[1]), dtype=np.float32)
    np.add.at(out, np.array(dono), v)
    out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-9
    return out


def fts_consulta(texto, max_termos=40):
    """Consulta FTS5 (OR) com as palavras mais longas do texto: texto falado tem muita palavra vazia."""
    termos = [t for t in re.findall(r"\w[\w-]*", texto.lower(), flags=re.UNICODE) if len(t) > 3]
    termos = sorted(dict.fromkeys(termos), key=lambda t: -len(t))[:max_termos]
    return " OR ".join(f'"{t}"' for t in termos) or '""'


class Livros:
    """Trechos dos livros com vetores em memória (carrega uma vez): busca híbrida restrita a obras."""

    def __init__(self, con=None):
        self.con = con or conectar()
        rows = self.con.execute("SELECT id, codigo, pagina, rotulo, vetor FROM trechos").fetchall()
        self.ids = np.array([r[0] for r in rows])
        self.cods = np.array([r[1] for r in rows])
        self.meta = {r[0]: (r[1], r[2], r[3]) for r in rows}
        self.pos = {r[0]: k for k, r in enumerate(rows)}
        self.mat = np.frombuffer(b"".join(r[4] for r in rows), dtype=np.float32).reshape(len(rows), -1) if rows \
            else np.zeros((0, 384), dtype=np.float32)

    def buscar(self, vetor, texto, obras=None, k=5, extra=()):
        """[(id, codigo, pagina, rotulo, cosseno, rrf)] — fusão por ranking (RRF) do BM25 e do cosseno;
        o cosseno é guardado porque é a medida calibrável ("coberto")."""
        sims = self.mat @ vetor
        if obras:
            sims = np.where(np.isin(self.cods, list(obras)), sims, -9)
        sem = np.argsort(-sims)[:50]
        filt, args = "", []
        if obras:
            filt = f" AND t.codigo IN ({','.join('?' * len(obras))})"
            args = list(obras)
        consulta = fts_consulta(texto + " " + " ".join(extra))
        try:
            lex = [r[0] for r in self.con.execute(
                f"SELECT t.id FROM trechos_fts f JOIN trechos t ON t.id = f.rowid WHERE trechos_fts MATCH ?{filt} "
                f"ORDER BY bm25(trechos_fts) LIMIT 50", [consulta, *args])]
        except sqlite3.OperationalError:
            lex = []
        score = {}
        for rank, i in enumerate(lex):
            score[i] = score.get(i, 0) + 1 / (60 + rank)
        for rank, p in enumerate(sem):
            if sims[p] > -9:
                i = int(self.ids[p])
                score[i] = score.get(i, 0) + 1 / (60 + rank)
        top = sorted(score, key=lambda i: -score[i])[:k]
        return [(i, *self.meta[i], float(self.mat[self.pos[i]] @ vetor), score[i]) for i in top]

    def texto(self, tid):
        r = self.con.execute("SELECT texto FROM trechos WHERE id = ?", (tid,)).fetchone()
        return r[0] if r else None


def para_blob(v):
    return np.asarray(v, dtype=np.float32).tobytes()


def de_blob(b):
    return np.frombuffer(b, dtype=np.float32)


def catalogo():
    return {c["codigo"]: c for c in json.load(open(config.CATALOGO, encoding="utf-8"))}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
