"""Apoio dos testes das gravações estruturadas: índice de busca temporário e um "modelo" de vetores falso
(saco de palavras com hash), para não carregar o modelo real nem tocar o índice de verdade."""
import hashlib
import json
import re
import sqlite3

import numpy as np

from pscpp import indice


def embed_falso(textos):
    out = []
    for t in textos:
        v = np.zeros(384, dtype=np.float32)
        for w in re.findall(r"\w+", t.lower()):
            if len(w) > 3:
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 384] += 1
        out.append(v)
    return out


def indice_tmp(caminho, livros=()):
    """Índice com a tabela dos livros. livros: [(id, codigo, pagina, rotulo, texto)]."""
    ix = indice.conectar(caminho)
    ix.executescript("""CREATE TABLE trechos(id INTEGER PRIMARY KEY, codigo TEXT, pagina INTEGER, rotulo TEXT, texto TEXT, vetor BLOB);
        CREATE VIRTUAL TABLE trechos_fts USING fts5(texto, content='trechos', content_rowid='id',
            tokenize='unicode61 remove_diacritics 2');""")
    vs = indice.vetores([l[4] for l in livros], embed_falso)
    for l, v in zip(livros, vs):
        ix.execute("INSERT INTO trechos VALUES (?,?,?,?,?,?)", (*l, indice.para_blob(v)))
        ix.execute("INSERT INTO trechos_fts(rowid, texto) VALUES (?, ?)", (l[0], l[4]))
    ix.commit()
    indice.preparar(ix)
    return ix


def gravacao(con, nome, segmentos, topico=None, obra=None, pastas=("A",), criado="2026-12-01 10:00:00", bytes_=1000):
    """Grava uma gravação (com cópias em outras pastas) e a transcrição da primeira cópia."""
    for p in pastas:
        con.execute("INSERT INTO gravacao(caminho, pasta, nome, bytes, duracao_s, topico, obra, vinculo) VALUES (?,?,?,?,?,?,?,?)",
                    (f"C:/{p}/{nome}", f"C:/{p}", nome, bytes_, segmentos[-1][1] if segmentos else 0, topico, obra,
                     "topico" if topico else "obra"))
    con.execute("INSERT INTO transcricao(caminho, modelo, idioma, texto, segmentos, criado_em) VALUES (?,?,?,?,?,?)",
                (f"C:/{pastas[0]}/{nome}", "small", "pt", " ".join(s[2] for s in segmentos), json.dumps(segmentos), criado))
    con.commit()
