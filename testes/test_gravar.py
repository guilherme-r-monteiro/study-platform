import datetime
import json

from pscpp import atividade, gravar

from test_atividade import _base


def test_gravar_no_leitor_marca_secao_e_versiona(tmp_path):
    con, (s1, s2, _) = _base(tmp_path)
    con.execute("INSERT INTO parametro(chave, valor) VALUES ('pasta_gravacoes_leitor', ?)",
                (json.dumps(str(tmp_path / "grav")),))
    con.commit()
    assert con.execute("SELECT gravado FROM biblio_secao WHERE id = ?", (s1,)).fetchone()[0] == 0

    r1 = gravar.salvar(con, s1, b"abc", "audio/webm;codecs=opus", 42.0, 1, agora=datetime.datetime(2026, 12, 5, 10))
    s = con.execute("SELECT chars, gravado FROM biblio_secao WHERE id = ?", (s1,)).fetchone()
    assert s["gravado"] == s["chars"] > 0
    assert (tmp_path / "grav" / "X" / r1["arquivo"]).read_bytes() == b"abc" and r1["arquivo"].endswith(".webm")
    g = con.execute("SELECT vinculo, obra, duracao_s FROM gravacao WHERE rowid = ?", (r1["gid"],)).fetchone()
    assert tuple(g) == ("secao", "X", 42.0)

    # regravar no mesmo segundo: arquivo novo, versão anterior desativada, nada apagado
    r2 = gravar.salvar(con, s1, b"def", "audio/mp4", 30.0, None, agora=datetime.datetime(2026, 12, 5, 10))
    assert r2["arquivo"] != r1["arquivo"] and r2["arquivo"].endswith(".m4a") and r2["substitui"] == r1["id"]
    assert len(list((tmp_path / "grav" / "X").iterdir())) == 2
    vs = gravar.da_secao(con, s1)
    assert [v["ativa"] for v in vs] == [1, 0] and vs[0]["id"] == r2["id"] and not vs[0]["transcrita"]

    # conta como estudo feito na plataforma
    assert con.execute("SELECT COUNT(*) FROM atividade WHERE tipo = 'gravacao_secao' AND secao = ?",
                       (s1,)).fetchone()[0] == 2
    assert atividade.estado_secao(con, s1)["exposicoes"] == 1

    # sem versão ativa, volta a azul ∪ ouvido
    con.execute("UPDATE gravacao_secao SET ativa = 0")
    gravar.atualizar_gravado(con, s1)
    assert con.execute("SELECT gravado FROM biblio_secao WHERE id = ?", (s1,)).fetchone()[0] == 0


def test_revisar_por_secao_e_capitulo(tmp_path):
    from pscpp import revisao
    con, (s1, s2, s3) = _base(tmp_path)
    for i, s in enumerate((s1, s1, s2), 1):
        con.execute("INSERT INTO questao(id, origem, simulado, numero, texto, gabarito, obra) VALUES (?, 'SP', 1, ?, 'q', 'A', 'X')",
                    (f"SP-1-{i}", i))
        con.execute("INSERT INTO questao_secao(questao, secao, rank, score) VALUES (?, ?, 1, 1.0)", (f"SP-1-{i}", s))
    con.commit()
    sec = revisao.montar(con, None, None, None, 15, cs=revisao.candidatos_secoes(con, [s1]))
    assert sorted(c["ref"] for c in sec) == ["SP-1-1", "SP-1-2"]
    cap = revisao.candidatos_secoes(con, [s1, s2, s3])
    assert len(cap) == 3 and {c["motivo"] for c in cap} == {"novo"}
    # nota no card vira atividade da seção (sem tópico)
    revisao.revisar(con, sec[0]["card"], 3)
    assert atividade.estado_secao(con, s1)["cards"] == 1
    assert revisao.recall_sugerido(con, None)["n"] == 0


def test_hoje_mostra_giro_fechado_por_estudo_livre(tmp_path):
    from fastapi.testclient import TestClient
    from pscpp.web.app import criar_app
    con, (s1, s2, _) = _base(tmp_path)
    agora = datetime.datetime.now()
    con.execute("INSERT INTO giro_escala VALUES (1, 1), (2, 1), (3, 1), (4, 4)")
    for s in (s1, s2):
        atividade.registrar_leitura(con, s, 120, quando=agora.isoformat(sep=" ", timespec="seconds"))
    con.close()
    d = TestClient(criar_app(tmp_path / "t.sqlite")).get("/api/hoje").json()
    assert [(x["id"], x["livre"]) for x in d["livres"]] == [(1, agora.date().isoformat())]
    assert d["livres"][0]["ultimo_total"] == agora.date().isoformat()


def test_lacunas_por_peso_e_gravado(tmp_path):
    from pscpp import matriz
    con, (s1, s2, s3) = _base(tmp_path)
    for i, s in enumerate((s1, s1, s1, s2), 1):
        con.execute("INSERT INTO questao(id, origem, simulado, numero, texto, gabarito, obra) VALUES (?, 'SP', 1, ?, 'q', 'A', 'X')",
                    (f"SP-1-{i}", i))
        con.execute("INSERT INTO questao_secao(questao, secao, rank, score) VALUES (?, ?, 1, 1.0)", (f"SP-1-{i}", s))
    con.commit()
    pesos = {"X": (0.5, "Obra X")}
    ls = matriz.lacunas(con, pesos)
    assert [(x["secao"], x["questoes"], x["unidade"]) for x in ls] == [(s1, 3, "secao"), (s2, 1, "secao")]
    assert abs(ls[0]["peso"] - 0.375) < 1e-9
    con.execute("UPDATE biblio_secao SET gravado = chars WHERE id = ?", (s1,))  # gravada inteira: sai das lacunas
    assert [x["secao"] for x in matriz.lacunas(con, pesos)] == [s2]
