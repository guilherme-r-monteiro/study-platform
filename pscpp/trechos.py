"""Gravações estruturadas (roadmap R1–R4): janelas das transcrições no índice de busca, ligação com os livros e com
as questões, e recorte em trechos que viram cards.

  python -m pscpp.trechos atualizar     roda todas as etapas para o que é novo (o transcritor chama depois de cada lote)
  python -m pscpp.trechos buscar "termo" [-k 8]   busca nas gravações (palavra exata + significado)

Tudo é incremental: uma gravação já processada só volta a ser processada se a transcrição mudar.
Os arquivos de áudio não são tocados: um trecho é uma referência (gravação, início, fim)."""
import argparse
import datetime
import json
import sys
import time

import numpy as np

from . import config, db, indice

ALVO_S = 45     # duração mínima de uma janela
PASSO_S = 30    # início da próxima janela (sobreposição ~15 s)


def agora():
    return datetime.datetime.now().isoformat(timespec="seconds")


# ------------------------------------------------------------------ R1 · janelas
def janelas_de(segmentos, alvo=ALVO_S, passo=PASSO_S):
    """[(inicio, fim, texto)] a partir dos segmentos [início, fim, texto] do faster-whisper: cada janela junta
    segmentos inteiros até somar `alvo` s; a próxima começa no primeiro segmento a `passo` s do início da anterior."""
    segs = [s for s in segmentos if (s[2] or "").strip()]
    out, n, i = [], len(segs), 0
    while i < n:
        ini, j = segs[i][0], i
        while j < n - 1 and segs[j][1] - ini < alvo:
            j += 1
        out.append((round(ini, 2), round(segs[j][1], 2), " ".join(s[2].strip() for s in segs[i:j + 1])))
        if j == n - 1:
            break
        k = i + 1
        while k < n and segs[k][0] < ini + passo:
            k += 1
        i = k if k <= j else j + 1
    return out


def transcritas(con):
    """{chave: (transcrito_em, segmentos)} de cada gravação única com transcrição (uma cópia por grupo)."""
    out = {}
    for chave, criado, segs in con.execute("""
            SELECT lower(g.nome) || '|' || g.bytes, t.criado_em, t.segmentos FROM transcricao t
            JOIN gravacao g ON g.caminho = t.caminho ORDER BY t.criado_em"""):
        out.setdefault(chave, (criado, segs))
    return out


def apagar_chave(con, chave):
    """Tira as janelas de uma gravação (e o que depende delas) do banco da plataforma."""
    ids = [r[0] for r in con.execute("SELECT id FROM janela WHERE chave = ?", (chave,))]
    for tab in DEPENDENTES:
        try:
            con.executemany(f"DELETE FROM {tab} WHERE janela = ?", [(i,) for i in ids])
        except Exception:
            pass
    con.execute("DELETE FROM janela WHERE chave = ?", (chave,))
    try:
        con.execute("DELETE FROM etapa_gravacao WHERE chave = ?", (chave,))
    except Exception:
        pass


# tabelas com coluna `janela` (fases seguintes): saem junto quando a transcrição é refeita
DEPENDENTES = ["trecho_fonte", "trecho_fonte_aval", "divergencia", "questao_trecho"]


def atualizar_janelas(con, ix, embed=None, aviso=print):
    """R1: janelas novas no banco e no índice. Devolve as chaves processadas agora."""
    indice.preparar(ix)
    feitas = dict(con.execute("SELECT chave, transcrito_em FROM janela_gravacao"))
    nomes = dict(con.execute("SELECT chave, nome FROM gravacao_unica"))
    novas = []
    for chave, (criado, segs) in transcritas(con).items():
        if feitas.get(chave) == criado:
            continue
        js = janelas_de(json.loads(segs or "[]"))
        apagar_chave(con, chave)
        con.executemany("INSERT INTO janela(chave, inicio, fim, texto) VALUES (?,?,?,?)", [(chave, *j) for j in js])
        # índice: reaproveita o que já está lá se as janelas são as mesmas (outra cópia do banco já indexou)
        no_ix = ix.execute("SELECT inicio, texto FROM gravacao_trechos WHERE chave = ? ORDER BY inicio", (chave,)).fetchall()
        if [(a, t) for a, _, t in js] != [tuple(r) for r in no_ix]:
            velhos = [r[0] for r in ix.execute("SELECT rowid FROM gravacao_trechos WHERE chave = ?", (chave,))]
            ix.executemany("DELETE FROM gravacao_trechos_fts WHERE rowid = ?", [(r,) for r in velhos])
            ix.execute("DELETE FROM gravacao_trechos WHERE chave = ?", (chave,))
            vs = indice.vetores([t for _, _, t in js], embed)
            for (a, b, t), v in zip(js, vs):
                rid = ix.execute("INSERT INTO gravacao_trechos(chave, inicio, fim, nome, texto, vetor) VALUES (?,?,?,?,?,?)",
                                 (chave, a, b, nomes.get(chave), t, indice.para_blob(v))).lastrowid
                ix.execute("INSERT INTO gravacao_trechos_fts(rowid, texto) VALUES (?, ?)", (rid, t))
            ix.commit()
        con.execute("INSERT OR REPLACE INTO janela_gravacao VALUES (?,?,?,?)", (chave, criado, len(js), agora()))
        con.commit()
        novas.append(chave)
        if aviso:
            aviso(f"  janelas: {nomes.get(chave) or chave} · {len(js)}")
    return novas


def vetores_janelas(con, ix, ids=None):
    """{janela_id: vetor} lidos do índice (pela chave e início)."""
    filtro = f"WHERE j.id IN ({','.join(map(str, ids))})" if ids is not None else ""
    if ids is not None and not ids:
        return {}
    rows = con.execute(f"SELECT j.id, j.chave, j.inicio FROM janela j {filtro}").fetchall()
    out = {}
    por_chave = {}
    for i, c, a in rows:
        por_chave.setdefault(c, {})[a] = i
    for c, m in por_chave.items():
        for a, b in ix.execute("SELECT inicio, vetor FROM gravacao_trechos WHERE chave = ?", (c,)):
            if a in m and b:
                out[m[a]] = indice.de_blob(b)
    return out


def buscar(ix, consulta, k=8, embed=None):
    """Busca híbrida nas gravações: [(chave, nome, inicio, fim, texto, score)]."""
    lex = [r[0] for r in ix.execute("SELECT rowid FROM gravacao_trechos_fts WHERE gravacao_trechos_fts MATCH ? "
                                    "ORDER BY rank LIMIT 50", (indice.fts_consulta(consulta),))]
    rows = ix.execute("SELECT rowid, vetor FROM gravacao_trechos WHERE vetor IS NOT NULL").fetchall()
    score = {}
    for rank, r in enumerate(lex):
        score[r] = score.get(r, 0) + 1 / (60 + rank)
    if rows:
        mat = np.frombuffer(b"".join(r[1] for r in rows), dtype=np.float32).reshape(len(rows), -1)
        qv = indice.vetores([consulta], embed)[0]
        for rank, p in enumerate(np.argsort(-(mat @ qv))[:50]):
            score[rows[p][0]] = score.get(rows[p][0], 0) + 1 / (60 + rank)
    out = []
    for r in sorted(score, key=lambda x: -score[x])[:k]:
        c, n, a, b, t = ix.execute("SELECT chave, nome, inicio, fim, texto FROM gravacao_trechos WHERE rowid = ?", (r,)).fetchone()
        out.append((c, n, a, b, t, score[r]))
    return out


# ------------------------------------------------------------------ pipeline
def atualizar(con=None, ix=None, embed=None, aviso=print, etapas=None):
    """Roda R1 e as etapas pedidas para o que é novo. Sem `etapas`: só as AUTOMATICAS (R1 + R2, cobertura da
    bibliografia). R3 (questões) e R4 (cards) rodam só quando pedidas: `atualizar --etapas questoes,cards`."""
    etapas = AUTOMATICAS if etapas is None else tuple(etapas)
    con = con or db.conectar()
    ix = ix or indice.conectar()
    t0 = time.monotonic()
    r = {"janelas": atualizar_janelas(con, ix, embed, aviso)}
    for nome, etapa in ETAPAS:
        if nome not in etapas:
            continue
        r[nome] = etapa(con, ix, embed=embed, novas=r["janelas"], aviso=aviso)
    r["segundos"] = round(time.monotonic() - t0, 1)
    return r


ETAPAS = []  # (nome, função(con, ix, embed, novas, aviso)) — preenchida pelos módulos das fases seguintes
AUTOMATICAS = ("fontes", "secoes")  # depois de cada lote: cobertura (R2) e nível 2 por seção; questões e cards sob demanda


def _carregar_etapas():
    """Importa os módulos das fases seguintes, que se registram em ETAPAS."""
    import importlib
    for m in ("pscpp.cobertura", "pscpp.ligacao", "pscpp.cards", "pscpp.nivel2"):
        try:
            importlib.import_module(m)
        except ModuleNotFoundError as e:
            if e.name != m:
                raise


def mmss(s):
    s = int(round(s or 0))
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m pscpp.trechos")
    sp = p.add_subparsers(dest="cmd", required=True)
    at = sp.add_parser("atualizar")
    at.add_argument("--etapas", help="além de R1: fontes,questoes,cards (padrão: fontes)")
    b = sp.add_parser("buscar")
    b.add_argument("consulta")
    b.add_argument("-k", type=int, default=8)
    a = p.parse_args(argv)
    if a.cmd == "atualizar":
        _carregar_etapas()
        r = atualizar(etapas=a.etapas.split(",") if a.etapas else None)
        print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in r.items()}, ensure_ascii=False))
    else:
        ix = indice.conectar()
        for c, n, ini, fim, t, s in buscar(ix, a.consulta, a.k):
            print(f"\n[{n or c} | {mmss(ini)}–{mmss(fim)} | score {s:.4f}]\n{t}")


if __name__ == "__main__":
    # as etapas se registram em pscpp.trechos (não em __main__): roda pelo módulo importado
    from pscpp import trechos as _t
    _t.main()
