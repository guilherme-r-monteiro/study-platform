"""R4 · trechos de áudio = cards; R5 · revisão alternada com FSRS."""
import datetime

import numpy as np
import pytest
from fastapi.testclient import TestClient

from pscpp import cards, cobertura, db, indice, ligacao, revisao, trechos
from pscpp.web.app import criar_app
from apoio import embed_falso, gravacao, indice_tmp

LIVROS = [(1, "METOC", 10, "100", "O nevoeiro de advecção ocorre quando ar quente e úmido passa sobre água fria. Outra frase qualquer sem nada."),
          (2, "METOC", 11, "101", "Ciclones extratropicais associam-se a frentes frias e massas polares.")]


def test_segmentar_respeita_30_a_120_e_corta_no_assunto():
    v = {k: np.eye(4, dtype=np.float32)[0 if k < 4 else 1] for k in range(8)}   # assunto muda na janela 4
    js = [(k, k * 30.0, k * 30.0 + 45) for k in range(8)]
    seg = cards.segmentar(js, v)
    assert [s[2] for s in seg] == [[0, 1, 2, 3], [4, 5, 6, 7]]
    assert all(30 <= b - a <= 135 for a, b, _ in seg) and seg[-1][1] == 255
    assert seg[0][1] == seg[1][0]                                    # sem sobreposição


def test_lacuna_troca_termo_comum():
    f, alvo = cards.lacuna("O nevoeiro de advecção ocorre sobre água fria. Ciclones são outra coisa.", "falamos da advecção hoje")
    assert "____" in f and alvo == "advecção"
    assert cards.lacuna("Nada a ver aqui com o assunto falado.", "rebocador") is None


@pytest.fixture
def bases(tmp_path):
    con = db.conectar(tmp_path / "p.sqlite")
    ix = indice_tmp(tmp_path / "ix.sqlite", LIVROS)
    con.executemany("INSERT INTO giro_escala VALUES(?, ?)", [(1, 1), (2, 1), (3, 1)])
    con.execute("INSERT INTO giro_topico(id, titulo, elegivel, giro, ultimo, obra, capitulo) "
                "VALUES (420, 'MET - Nevoeiro', 1, 1, '2026-11-01', 'METOC', 'Cap 5')")
    for k, (txt, gab) in enumerate([("Nevoeiro com ar quente sobre água fria?\n(a) radiação\n(b) advecção quente úmido fria\n(c) x\n(d) y\n(e) z", "B"),
                                    ("Massas polares?\n(a) ciclones extratropicais frentes frias\n(b) x\n(c) y\n(d) w\n(e) z", "A")]):
        qid = f"SP1-0{k + 1}"
        con.execute("INSERT INTO questao(id, origem, simulado, numero, texto, gabarito, obra, secao, paginas) "
                    "VALUES (?, 'SP', 1, ?, ?, ?, 'METOC', 'Cap 5', '100')", (qid, k + 1, txt, gab))
        con.execute("INSERT INTO resposta(questao, origem, ordem, data, resposta, acerto) VALUES (?, 'planilha', 1, '2026-11-01', 'C', 0)", (qid,))
    segs = [[k * 15.0, k * 15.0 + 15, t] for k, t in enumerate(
        ["nevoeiro de advecção", "ar quente úmido", "sobre água fria", "advecção de novo", "nevoeiro", "fria",
         "ciclones extratropicais", "frentes frias", "massas polares", "ciclones", "frentes", "polares"])]
    gravacao(con, "420 - MET - Nevoeiro.m4a", segs, topico=420, obra="METOC", pastas=("A", "B"))
    trechos.atualizar_janelas(con, ix, embed_falso, aviso=None)
    cobertura.atualizar(con, ix, embed_falso, aviso=None, livros=indice.Livros(ix))
    con.execute("INSERT INTO parametro(chave, valor) VALUES ('limite_questao', '0.3'), ('limite_coberto', '0.2')")
    ligacao.atualizar(con, ix, embed_falso, aviso=None)
    cards.atualizar(con, ix, embed_falso, aviso=None)
    return con, ix


def test_trechos_viram_cards_sem_duplicar_copias(bases):
    con, ix = bases
    ts = con.execute("SELECT inicio, fim, topico, frente_tipo, frente, capitulo FROM trecho ORDER BY inicio").fetchall()
    assert ts and ts[0][0] == 0 and ts[-1][1] == 180 and all(t[2] == 420 for t in ts)
    assert {t[3] for t in ts} <= {"questao", "lacuna", "explique"} and ts[0][3] == "questao"
    n = con.execute("SELECT COUNT(*) FROM card WHERE tipo = 'AUDIO'").fetchone()[0]
    assert n == len(ts)                                    # 2 cópias, 1 conjunto de cards
    assert cards.atualizar(con, ix, embed_falso, aviso=None) == []


def test_revisao_intercala_e_fsrs(bases):
    con, ix = bases
    sel = revisao.montar(con, 420, "q.obra = ? AND COALESCE(q.secao, '') = ?", ("METOC", "Cap 5"), n=10)
    tipos = [c["tipo"] for c in sel]
    assert set(tipos) == {"SP", "AUDIO"} and tipos[0] == "SP" and tipos[1] == "AUDIO"
    assert {c["motivo"] for c in sel if c["tipo"] == "SP"} == {"errada"}
    c0 = sel[0]["card"]
    r = revisao.revisar(con, c0, 3, topico=420)
    assert r["dias"] >= 0 and con.execute("SELECT nota FROM card_revisao WHERE card = ?", (c0,)).fetchone()[0] == 3
    revisao.revisar(con, sel[1]["card"], 1, topico=420)
    s = revisao.recall_sugerido(con, 420)
    assert s["n"] == 2 and s["media"] == pytest.approx(0.5) and s["recall"] in (0.4, 0.6)
    # o card revisado não vence hoje: sai das prioridades
    sel2 = revisao.montar(con, 420, "q.obra = ? AND COALESCE(q.secao, '') = ?", ("METOC", "Cap 5"), n=2)
    assert c0 not in [c["card"] for c in sel2]


def test_card_unico(bases):
    con, ix = bases
    c = cards.card_unico(con, ix)
    assert c and c["topico"] == 420
    ativos = con.execute("SELECT COUNT(*) FROM card WHERE tipo = 'AUDIO' AND ativo = 1").fetchone()[0]
    assert ativos == 1 and c["frente_tipo"] in ("questao", "explique")
