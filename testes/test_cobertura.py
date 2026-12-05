"""R2 · gravação × bibliografia: ligação janela → passagem, cobertura, lacunas, divergências e calibração."""
import pytest
from fastapi.testclient import TestClient

from pscpp import cobertura, db, indice, trechos
from pscpp.web.app import criar_app
from apoio import embed_falso, gravacao, indice_tmp

LIVROS = [(1, "METOC", 10, "100", "O nevoeiro de advecção forma-se quando ar quente e úmido passa sobre água fria; visibilidade 1000 metros."),
          (2, "METOC", 11, "101", "Nevoeiro de radiação ocorre no continente em noites calmas e céu limpo."),
          (3, "METOC", 40, "300", "Ciclones extratropicais, frentes frias e massas de ar polar."),
          (4, "TUG", 5, "5", "Escort tug towing staple bollard pull.")]


@pytest.fixture
def bases(tmp_path):
    con = db.conectar(tmp_path / "p.sqlite")
    ix = indice_tmp(tmp_path / "ix.sqlite", LIVROS)
    con.execute("INSERT INTO giro_topico(id, titulo, obra, capitulo) VALUES (420, 'MET - Nevoeiro', 'METOC', 'Cap 5')")
    for k, (pag, sec) in enumerate([("100", "Cap 5"), ("100,101", "Cap 5"), ("300", "Cap 9"), ("300", "Cap 9")]):
        con.execute("INSERT INTO questao(id, origem, obra, secao, paginas, texto) VALUES (?, 'SP', 'METOC', ?, ?, 'q')",
                    (f"SP1-{k}", sec, pag))
    segs = [[0, 20, "nevoeiro de advecção ar quente úmido sobre água fria"], [20, 50, "visibilidade 500 metros"]]
    gravacao(con, "420 - MET - Nevoeiro.m4a", segs, topico=420, obra="METOC")
    trechos.atualizar_janelas(con, ix, embed_falso, aviso=None)
    return con, ix


def test_liga_restrito_a_obra_e_incremental(bases):
    con, ix = bases
    livros = indice.Livros(ix)
    assert cobertura.atualizar(con, ix, embed_falso, aviso=None, livros=livros)
    rows = con.execute("SELECT trecho, obra, posicao FROM trecho_fonte ORDER BY posicao").fetchall()
    assert rows[0][:2] == (1, "METOC") and {r[1] for r in rows} == {"METOC"}   # TUG fica de fora
    assert cobertura.atualizar(con, ix, embed_falso, aviso=None, livros=livros) == []
    caps = dict(con.execute("SELECT trecho, capitulo FROM livro_trecho"))
    assert caps == {1: "Cap 5", 2: "Cap 5", 3: "Cap 9", 4: None}   # toda a bibliografia é mapeada (TUG sem questão)


def test_bibliografia_capitulos_paginas(bases):
    con, ix = bases
    cobertura.atualizar(con, ix, embed_falso, aviso=None, livros=indice.Livros(ix))
    con.execute("INSERT INTO parametro(chave, valor) VALUES ('limite_coberto', '0.3')")
    b = cobertura.bibliografia(con, ix)
    met = next(o for o in b["obras"] if o["obra"] == "METOC")
    assert b["obras"][0]["obra"] == "METOC" and met["peso"] == 1 and met["questoes"] == 4   # ordem: peso na prova
    assert met["passagens"] == 3 and met["cobertas"] >= 1 and met["transcritas"] == met["gravacoes"] == 1
    assert next(o for o in b["obras"] if o["obra"] == "TUG")["peso"] == 0
    assert [(l["obra"], l["capitulo"], l["questoes"]) for l in b["lacunas"]] == [("METOC", "Cap 9", 2)]
    assert b["acervo"]["transcritas"] == b["acervo"]["gravacoes"] == 1
    caps = cobertura.capitulos(con, "METOC")
    assert [c["capitulo"] for c in caps][:2] in (["Cap 5", "Cap 9"], ["Cap 9", "Cap 5"]) and caps[0]["peso"] == 0.5
    pgs = cobertura.paginas(con, "METOC", "Cap 5")
    assert [(p["rotulo"], p["questoes"]) for p in pgs] == [("100", 2), ("101", 1)]
    assert pgs[0]["melhor"] and pgs[0]["melhor"]["gid"]
    d = [tuple(r) for r in con.execute("SELECT unidade, valor_janela, valores_livro FROM divergencia")]
    assert ("m", 500.0, "[1000.0]") in d


def test_divergencias_mesma_unidade():
    assert cobertura.divergencias("velocidade de 12 nós e 30 graus", "speed 10 knots, 30°") == [("nó", 12.0, [10.0])]
    assert cobertura.divergencias("3 peias", "120°") == []


def test_calibracao(bases):
    con, _ = bases
    for k, (c, ok) in enumerate([(0.9, 1), (0.8, 1), (0.75, 1), (0.7, 1), (0.66, 1), (0.6, 0), (0.5, 0), (0.4, 0), (0.3, 0), (0.2, 0)]):
        con.execute("INSERT INTO trecho_fonte(janela, trecho, cosseno, posicao) VALUES (?, ?, ?, 0)", (100 + k, 9, c))
        con.execute("INSERT INTO trecho_fonte_aval(janela, trecho, ok) VALUES (?, 9, ?)", (100 + k, ok))
    r = cobertura.calibrar(con)
    assert r["calibrado"] and r["limite"] == 0.66 and r["acuracia"] == 1.0
    assert cobertura.limite(con) == 0.66


def test_api(bases, tmp_path):
    con, ix = bases
    cobertura.atualizar(con, ix, embed_falso, aviso=None, livros=indice.Livros(ix))
    c = TestClient(criar_app(tmp_path / "p.sqlite", caminho_indice=tmp_path / "ix.sqlite"))
    assert c.get("/api/cobertura").json()["obras"][0]["obra"] == "METOC"
    b = c.get("/api/cobertura").json()
    assert b["lacunas"] and b["acervo"]["gravacoes"] == 1
    assert c.get("/api/cobertura?obra=METOC").json()["capitulos"]
    assert c.get("/api/cobertura?obra=METOC&capitulo=Cap 5").json()["paginas"][0]["rotulo"] == "100"
    p = c.get("/api/calibracao").json()
    assert p["par"]["passagem"]["obra"] == "METOC" and p["n"] == 0
    r = c.post("/api/calibracao", json={"janela": p["par"]["janela"]["id"], "trecho": p["par"]["trecho"], "ok": 1}).json()
    assert r["n"] == 1
