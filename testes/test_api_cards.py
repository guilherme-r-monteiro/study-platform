"""API e telas das fases R3–R6 (ouvir o trecho, cobertura do tópico, sessão de revisão).
Reaproveita as fixtures `bases` dos testes de cada fase."""
import time

import pytest
from fastapi.testclient import TestClient

from pscpp import ligacao
from apoio import embed_falso
from pscpp.web.app import criar_app
import test_ligacao
import test_cards


@pytest.fixture
def bases_ligacao(tmp_path):
    yield from _fix(test_ligacao.bases, tmp_path)


@pytest.fixture
def bases_cards(tmp_path):
    yield from _fix(test_cards.bases, tmp_path)


def _fix(f, tmp_path):
    yield f.__wrapped__(tmp_path)


def test_trechos_da_questao_e_cobertura_api(bases_ligacao, tmp_path):
    con, ix = bases_ligacao
    ligacao.atualizar(con, ix, embed_falso, aviso=None)
    con.execute("INSERT INTO parametro(chave, valor) VALUES ('limite_questao', '0.5')")
    con.commit()
    t = ligacao.trechos_da_questao(con, "SP1-01")
    assert t and t[0]["inicio"] == 0 and t[0]["nome"].startswith("420")
    c = TestClient(criar_app(tmp_path / "p.sqlite", caminho_indice=tmp_path / "ix.sqlite"))
    assert c.get("/api/questao/SP1-01/trechos").json()["trechos"][0]["gid"] == t[0]["gid"]
    cob = c.get("/api/topicos/420/cobertura").json()
    assert cob["questoes"] == 2 and cob["cobertas"] >= 1


def test_api_sessao_de_revisao(bases_cards, tmp_path):
    con, ix = bases_cards
    c = TestClient(criar_app(tmp_path / "p.sqlite", caminho_indice=tmp_path / "ix.sqlite"))
    d = c.get("/api/topicos/420/revisao?n=6").json()
    au = next(x for x in d["cards"] if x["tipo"] == "AUDIO")
    assert au["audio"]["gid"] and au["audio"]["fim"] > au["audio"]["inicio"]
    v = c.get(f"/api/cards/{au['card']}/verso").json()
    assert v["texto"]
    sp = next(x for x in d["cards"] if x["tipo"] == "SP")
    corr = c.post("/api/respostas", json={"tipo": "revisao_card", "ref": "T420", "modo": "revisao", "sessao": d["sessao"],
                                          "respostas": [{"questao": sp["ref"], "resposta": "B"}]}).json()
    assert corr["sessao"] == d["sessao"]
    r = c.post(f"/api/cards/{sp['card']}/revisar", json={"nota": 4, "sessao": d["sessao"], "topico": 420}).json()
    assert r["recall"]["recall"] == 1.0
    assert c.post(f"/api/cards/{sp['card']}/revisar", json={"nota": 7}).status_code == 400
    # revisão não entra no Desempenho (só simulados)
    assert c.get("/api/desempenho").json()["n"] == 2
