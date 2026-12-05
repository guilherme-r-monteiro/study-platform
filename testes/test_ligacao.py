"""R3 · gravação × questões: janelas e passagens que respondem cada questão; cobertura do tópico."""
import json

import pytest
from fastapi.testclient import TestClient

from pscpp import db, indice, ligacao, trechos
from pscpp.web.app import criar_app
from apoio import embed_falso, gravacao, indice_tmp

LIVROS = [(1, "METOC", 10, "100", "Nevoeiro de advecção: ar quente úmido sobre água fria."),
          (2, "METOC", 11, "101", "Ciclones extratropicais e frentes frias polares.")]


@pytest.fixture
def bases(tmp_path):
    con = db.conectar(tmp_path / "p.sqlite")
    ix = indice_tmp(tmp_path / "ix.sqlite", LIVROS)
    con.executemany("INSERT INTO giro_escala VALUES(?, ?)", [(1, 1), (2, 1), (3, 1)])
    con.execute("INSERT INTO giro_topico(id, titulo, elegivel, giro, ultimo, obra, capitulo) "
                "VALUES (420, 'MET - Nevoeiro', 1, 1, '2026-11-01', 'METOC', 'Cap 5')")
    con.execute("INSERT INTO questao(id, origem, simulado, numero, texto, gabarito, obra, secao) VALUES "
                "('SP1-01', 'SP', 1, 1, 'Qual nevoeiro ocorre com ar quente sobre água fria?\n(a) radiação\n(b) advecção úmido quente\n(c) x\n(d) y\n(e) z', 'B', 'METOC', 'Cap 5')")
    con.execute("INSERT INTO questao(id, origem, simulado, numero, texto, gabarito, obra, secao) VALUES "
                "('SP1-02', 'SP', 1, 2, 'Frentes frias polares?\n(a) ciclones extratropicais\n(b) x\n(c) y\n(d) w\n(e) z', 'A', 'METOC', 'Cap 5')")
    con.execute("INSERT INTO questao(id, origem, simulado, numero, texto, gabarito, obra, secao) VALUES "
                "('SP1-03', 'SP', 1, 3, 'Nevoeiro advecção?\n(a) quente úmido fria\n(b) x\n(c) y\n(d) w\n(e) z', 'A', 'TUG', 'Cap 1')")
    gravacao(con, "420 - MET - Nevoeiro.m4a", [[0, 50, "nevoeiro de advecção ar quente úmido sobre água fria"]],
             topico=420, obra="METOC")
    trechos.atualizar_janelas(con, ix, embed_falso, aviso=None)
    return con, ix


def test_liga_questoes_da_mesma_obra(bases):
    con, ix = bases
    ligacao.atualizar(con, ix, embed_falso, aviso=None)
    pares = {r[0]: r[1] for r in con.execute("SELECT questao, score FROM questao_trecho")}
    assert "SP1-01" in pares and "SP1-03" not in pares          # SP1-03 é de outra obra
    assert pares["SP1-01"] > pares.get("SP1-02", 0)
    assert con.execute("SELECT trecho FROM questao_passagem WHERE questao = 'SP1-01' ORDER BY cosseno DESC").fetchone()[0] == 1
    assert ligacao.atualizar(con, ix, embed_falso, aviso=None) == []   # nada novo
    # gravação nova da obra: só ela é comparada
    gravacao(con, "421 - MET - Frentes.m4a", [[0, 50, "frentes frias polares ciclones extratropicais"]], obra="METOC", bytes_=5)
    trechos.atualizar_janelas(con, ix, embed_falso, aviso=None)
    assert len(ligacao.atualizar(con, ix, embed_falso, aviso=None)) == 1
    assert con.execute("SELECT COUNT(*) FROM questao_trecho WHERE questao = 'SP1-02'").fetchone()[0] >= 1
