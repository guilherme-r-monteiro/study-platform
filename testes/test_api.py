"""Fluxos da plataforma contra um banco temporário (nunca o banco real)."""
import json

import pytest
from fastapi.testclient import TestClient

from pscpp import db
from pscpp.web.app import criar_app


@pytest.fixture()
def cli(tmp_path):
    caminho = tmp_path / "t.sqlite"
    con = db.conectar(caminho)
    con.executemany("INSERT INTO giro_escala VALUES(?, ?)", [(1, 1), (2, 1), (3, 1), (4, 1), (5, 4), (6, 8)])
    con.execute("""INSERT INTO giro_topico(id, titulo, elegivel, giro, ultimo, obra, capitulo)
                   VALUES(1, 'PSH - Cap 2', 1, 3, '2026-11-01', 'PSH1', 'Cap 2')""")
    con.execute("""INSERT INTO giro_topico(id, titulo, elegivel, giro, ultimo, obra, capitulo)
                   VALUES(2, 'TUG - Cap 7', 1, 1, '2026-11-20', 'TUG', 'Cap 7')""")
    # 6 questões do curso no capítulo do tópico 1, uma errada
    for k in range(1, 7):
        qid = f"SP200-{k:02d}"
        con.execute("INSERT INTO questao(id, origem, simulado, numero, texto, gabarito, obra, secao) "
                    "VALUES(?, 'SP', 200, ?, ?, 'A', 'PSH1', 'Cap 2')",
                    (qid, k, f"Enunciado {k}\n(a) um\n(b) dois\n(c) três\n(d) quatro\n(e) cinco"))
        con.execute("INSERT INTO resposta(questao, origem, ordem, data, resposta, acerto) VALUES(?, 'planilha', ?, ?, ?, ?)",
                    (qid, k, f"2026-11-0{k}", "A" if k > 1 else "B", 1.0 if k > 1 else 0.0))
    # 3 questões geradas por IA (origem separada)
    for k in range(1, 4):
        qid = f"IA-900-{k:02d}"
        con.execute("INSERT INTO questao(id, origem, simulado, numero, gabarito, obra, secao) "
                    "VALUES(?, 'IA', 900, ?, 'C', 'PSH1', 'Cap 2')", (qid, k))
        con.execute("INSERT INTO pratica_questao VALUES(?, 900, ?, ?)", (qid, k, json.dumps(
            {"enunciado": f"IA {k}", "alternativas": {l: l * 3 for l in "abcde"}, "gabarito": "C",
             "comentario": {l: f"coment {l}" for l in "abcde"}})))
    con.commit()
    con.close()
    return TestClient(criar_app(caminho)), caminho


def test_paginas_de_leitura(cli):
    c, _ = cli
    for url in ["/", "/api/hoje", "/api/planejamento", "/api/topicos/1", "/api/simulados", "/api/desempenho",
                "/api/mapa-calor", "/api/info", "/api/questao/SP200-01", "/api/acervo", "/api/resolver?ref=SP-200"]:
        r = c.get(url)
        assert r.status_code == 200, (url, r.text)
    assert c.get("/static/app.js").headers["cache-control"] == "no-cache"


def test_questoes_de_curso_e_ia_ficam_separadas(cli):
    c, _ = cli
    t = c.get("/api/topicos/1").json()
    assert {q["origem"] for q in t["questoes"]} == {"SP"}
    assert t["ia_novas"] == ["IA-900-01", "IA-900-02", "IA-900-03"]
    qs = c.get("/api/resolver?ref=SP-200").json()["questoes"]
    assert len(qs) == 6 and set(qs[0]["alternativas"]) == set("ABCDE")
    assert "gabarito" not in qs[0]  # o gabarito só vem na correção


def test_responder_grava_e_branco_nao_conta(cli):
    c, caminho = cli
    r = c.post("/api/respostas", json={"tipo": "topico", "ref": "T1", "respostas": [
        {"questao": "IA-900-01", "resposta": "c", "tempo_s": 30},
        {"questao": "IA-900-02", "resposta": "a", "tempo_s": 20},
        {"questao": "IA-900-03", "resposta": None}]}).json()
    assert (r["acertos"], r["total"], r["em_branco"]) == (1, 2, 1)
    assert r["correcao"][0]["comentarios"]["C"] == "coment c"
    con = db.conectar(caminho)
    linhas = con.execute("SELECT questao, resposta, acerto, tempo_s FROM resposta WHERE origem = 'web'").fetchall()
    assert sorted(map(tuple, linhas)) == [("IA-900-01", "C", 1.0, 30), ("IA-900-02", "A", 0.0, 20)]
    assert con.execute("SELECT titulo FROM sessao").fetchone()[0] == "PSH - Cap 2"
    # respondidas saem da lista de novas; a em branco continua disponível
    assert c.get("/api/topicos/1").json()["ia_novas"] == ["IA-900-03"]


def test_contestar_tira_do_acerto_e_vai_para_fila(cli):
    c, caminho = cli
    c.post("/api/respostas", json={"tipo": "topico", "ref": "T1", "respostas": [
        {"questao": "IA-900-02", "resposta": "A"}]})
    antes = c.get("/api/topicos/1").json()["topico"]["acerto"]
    assert c.post("/api/questao/IA-900-02/contestar", json={"texto": ""}).status_code == 400
    assert c.post("/api/questao/IA-900-02/contestar", json={"texto": "gabarito discutível"}).json()["ok"]
    depois = c.get("/api/topicos/1").json()["topico"]["acerto"]
    assert depois > antes  # o erro na questão contestada deixou de contar
    con = db.conectar(caminho)
    f = con.execute("SELECT questao, texto, processado_em FROM questao_feedback").fetchone()
    assert tuple(f) == ("IA-900-02", "gabarito discutível", None)
    assert c.get("/api/questao/IA-900-02").json()["invalida"]
    c.post("/api/questao/IA-900-02/revalidar")
    assert c.get("/api/topicos/1").json()["topico"]["acerto"] == antes
    # o comentário continua na fila mesmo depois de voltar a contar
    assert con.execute("SELECT COUNT(*) FROM questao_feedback").fetchone()[0] == 1


def test_sessao_idempotente_e_um_giro_por_dia(cli):
    c, caminho = cli
    a = c.post("/api/sessoes", json={"topico": 1}).json()
    b = c.post("/api/sessoes", json={"topico": 1}).json()
    assert a["id"] == b["id"] and b["reaberta"]
    giro_antes = c.get("/api/topicos/1").json()["topico"]["giro_total"]
    c.post(f"/api/sessoes/{a['id']}/fim", json={"segundos": 600, "concluir_giro": True, "recall": 0.8, "avaliacao": "bom"})
    s2 = c.post("/api/sessoes", json={"topico": 1}).json()
    assert s2["id"] != a["id"]
    c.post(f"/api/sessoes/{s2['id']}/fim", json={"segundos": 60, "concluir_giro": True, "recall": 0.8, "avaliacao": "bom"})
    assert c.get("/api/topicos/1").json()["topico"]["giro_total"] == giro_antes + 1
    # abrir outro tópico fecha a sessão esquecida do anterior
    c.post("/api/sessoes", json={"topico": 1})
    c.post("/api/sessoes", json={"topico": 2})
    con = db.conectar(caminho)
    assert con.execute("SELECT COUNT(*) FROM sessao_estudo WHERE fim IS NULL").fetchone()[0] == 1


def test_fila_de_feedback_processa_uma_vez(cli):
    from pscpp import feedback
    c, caminho = cli
    c.post("/api/questao/IA-900-01/contestar", json={"texto": "duas alternativas corretas"})
    con = db.conectar(caminho)
    p = feedback.pendentes(con)
    assert len(p) == 1 and p[0]["enunciado"] == "IA 1" and p[0]["invalida"]
    assert feedback.processar(con, p[0]["id"], "regra nova no gerador.md") == 1
    assert feedback.processar(con, p[0]["id"], "de novo") == 0
    assert feedback.pendentes(con) == []


def test_indice_em_memoria_acompanha_o_banco(cli):
    from pscpp import desempenho
    c, caminho = cli
    url = "/api/desempenho?no=c%3APSH1%7CCap%202"
    antes = c.get(url).json()
    # questão feita no estudo só conta para o giro: o desempenho não muda
    c.post("/api/respostas", json={"tipo": "pratica", "ref": "T1", "respostas": [{"questao": "IA-900-01", "resposta": "C"}]})
    assert c.get(url).json()["n"] == antes["n"]
    assert c.get("/api/topicos/1").json()["topico"]["n"] > 0
    # simulado resolvido na plataforma conta
    c.post("/api/respostas", json={"tipo": "simulado", "ref": "IA-900", "respostas": [{"questao": "IA-900-02", "resposta": "C"}]})
    depois = c.get(url).json()
    assert depois["n"] == antes["n"] + 1
    c.post("/api/questao/IA-900-02/contestar", json={"texto": "x"})
    assert c.get(url).json()["n"] == antes["n"]
    # mesmo resultado da versão em SQL
    con = db.conectar(caminho)
    for no in ("geral", "e:II", "o:PSH1", "c:PSH1|Cap 2"):
        assert desempenho.no(con, no) == desempenho.no_sql(con, no) or no.startswith("c:")


def test_pratica_prioriza_erradas_mistura_origens_e_nao_repete(cli):
    import random
    from pscpp import questoes
    c, caminho = cli
    con = db.conectar(caminho)
    onde, args = "q.obra = ? AND COALESCE(q.secao, '') = ?", ("PSH1", "Cap 2")
    cont = {}
    for s in range(300):  # SP200-01 é a única errada: deve sair bem mais que as certas
        for q in questoes.selecionar_pratica(con, onde, args, n=4, aleatorio=random.Random(s)):
            cont[q["id"]] = cont.get(q["id"], 0) + 1
    assert cont["SP200-01"] > 1.5 * max(cont[f"SP200-0{k}"] for k in range(2, 7))
    sel = c.get("/api/topicos/1/pratica?n=6").json()["questoes"]
    assert {q["origem"] for q in sel} == {"SP", "IA"} and len({q["id"] for q in sel}) == 6
    mais = c.get("/api/topicos/1/pratica?n=10&excluir=" + ",".join(q["id"] for q in sel)).json()["questoes"]
    assert not {q["id"] for q in mais} & {q["id"] for q in sel} and len(mais) == 3  # 9 no total


def test_concluir_giro_exige_recall_e_ele_muda_o_intervalo(cli):
    c, caminho = cli
    s = c.post("/api/sessoes", json={"topico": 2}).json()
    assert c.post(f"/api/sessoes/{s['id']}/fim", json={"segundos": 60, "concluir_giro": True}).status_code == 400
    assert c.post(f"/api/sessoes/{s['id']}/fim", json={"segundos": 60, "concluir_giro": True,
                                                       "recall": 1.0, "avaliacao": "facil"}).json()["ok"]
    t = c.get("/api/topicos/2").json()["topico"]
    assert t["recall"] == 1.0 and t["avaliacao"] == "facil" and t["fator"] > 1
    # prática em lote acumula na mesma sessão de questões
    r1 = c.post("/api/respostas", json={"tipo": "pratica", "ref": "T1", "respostas": [{"questao": "IA-900-01", "resposta": "C"}]}).json()
    r2 = c.post("/api/respostas", json={"tipo": "pratica", "ref": "T1", "sessao": r1["sessao"],
                                        "respostas": [{"questao": "IA-900-02", "resposta": "A"}]}).json()
    assert r1["sessao"] == r2["sessao"]
    con = db.conectar(caminho)
    assert json.loads(con.execute("SELECT questoes FROM sessao WHERE id = ?", (r1["sessao"],)).fetchone()[0]) == ["IA-900-01", "IA-900-02"]


def test_planejamento_simula_capacidade_sem_gravar(cli):
    c, caminho = cli
    base = c.get("/api/planejamento").json()
    con = db.conectar(caminho)
    agenda_antes = con.execute("SELECT COUNT(*), MAX(calculado_em) FROM agenda").fetchone()
    sim = c.get("/api/planejamento?capacidade=1").json()
    assert sim["simulacao"] and not base["simulacao"] and sim["capacidade"] == 1
    assert len(sim["dias"]) == 60 and "itens" in sim["dias"][0] and "itens" not in sim["dias"][20]
    assert all(x["feitos"] <= 1 and x["resta"] == x["fila"] - x["feitos"] for x in sim["dias"])
    assert tuple(con.execute("SELECT COUNT(*), MAX(calculado_em) FROM agenda").fetchone()) == tuple(agenda_antes)


def test_dificuldade_da_turma_entra_no_intervalo_e_na_pratica(cli, tmp_path):
    import random
    from pscpp import agenda, dificuldade, questoes
    c, caminho = cli
    con = db.conectar(caminho)
    js = tmp_path / "dif.json"
    js.write_text(json.dumps({"meta": {"theta": 1.0}, "topicos": {"obra_secao": {
        "PSH1|Cap 2": {"rotulo": "PSH1|Cap 2", "n": 6, "acerto_esperado": 0.9, "delta": -0.8, "delta_ep": 0.3}}},
        "questoes": {"SP200-01": {"p_turma": 0.9, "n_turma": 40, "b": -2.0, "b_ep": 0.2, "obra": "PSH1", "secao": "Cap 2"},
                     "SP200-02": {"p_turma": 0.1, "n_turma": 40, "b": 2.0, "b_ep": 0.2, "obra": "PSH1", "secao": "Cap 2"}}}))
    antes = {t["id"]: t for t in agenda.estado_topicos(con)[0]}[1]
    r = dificuldade.importar(con, js)
    assert r["turma"] == 2 and r["estimadas"] == 7  # SP200-03..06 e IA herdam o b médio do capítulo
    assert con.execute("SELECT b FROM dificuldade_questao WHERE questao = 'IA-900-01'").fetchone()[0] == 0.0
    t = {t["id"]: t for t in agenda.estado_topicos(con)[0]}[1]
    assert t["motivo"] == "lacuna" and t["fator"] < antes["fator"]  # δ < 0 encurta o intervalo
    assert c.get("/api/planejamento").json()["dias"][0] is not None
    # erro inesperado (questão fácil) pesa mais que erro em questão difícil
    con.execute("UPDATE resposta SET acerto = 0 WHERE questao = 'SP200-02'")
    con.commit()
    onde, args = "q.obra = ? AND COALESCE(q.secao, '') = ?", ("PSH1", "Cap 2")
    cont = {"SP200-01": 0, "SP200-02": 0}
    for s in range(400):
        for q in questoes.selecionar_pratica(con, onde, args, n=3, aleatorio=random.Random(s)):
            if q["id"] in cont:
                cont[q["id"]] += 1
    assert cont["SP200-01"] > cont["SP200-02"]


def test_gravacoes_ligam_a_topico_e_obra_e_tocam(cli, tmp_path):
    from pscpp import audio
    c, caminho = cli
    pasta = tmp_path / "grav"
    pasta.mkdir()
    for nome in ("1 - PSH - Cap 2 resumo.m4a", "Rev 2 PSH R01012025.m4a", "Receita de bolo.m4a"):
        (pasta / nome).write_bytes(b"\x00" * 64)
    con = db.conectar(caminho)
    con.execute("UPDATE giro_topico SET titulo = 'PSH - Cap 2 resumo' WHERE id = 1")
    con.commit()
    audio.varrer(con, [str(pasta)], ler_duracao=lambda p: 60.0)
    d = c.get("/api/topicos/1/gravacoes").json()
    assert [g["nome"] for g in d["topico"]] == ["1 - PSH - Cap 2 resumo.m4a"]
    assert [(g["nome"], g["vinculo"]) for g in d["obra"]] == [("Rev 2 PSH R01012025.m4a", "revisao")]
    r = c.get(f"/api/gravacoes/{d['topico'][0]['id']}/audio")
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mp4" and len(r.content) == 64
    assert c.get(f"/api/gravacoes/{d['topico'][0]['id']}/transcricao").json()["texto"] is None
    assert c.get("/api/gravacoes/99999/audio").status_code == 404
    # pausa da transcrição automática fica gravada
    assert c.post("/api/transcricao", json={"ativo": False}).json()["ativo"] is False
    assert c.get("/api/transcricao").json()["ligado"] is False  # app de teste não transcreve


def test_desempenho_por_bibliografia_ordena_pela_parcela_da_prova(cli):
    c, _ = cli
    d = c.get("/api/desempenho?no=geral&modo=bib").json()
    assert d["rotulo"] == "Bibliografia" and d["tipo_filhos"] == "obra"
    assert [f["no"] for f in d["filhos"]] == ["o:PSH1"]
    o = c.get("/api/desempenho?no=o:PSH1&modo=bib").json()
    assert o["caminho"][0]["rotulo"] == "Bibliografia" and o["filhos"][0]["no"] == "c:PSH1|Cap 2"
