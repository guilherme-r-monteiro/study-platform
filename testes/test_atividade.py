import types

from pscpp import agenda, atividade, bibliografia, db


def _par(t):
    return dict(slide=1, titulo=False, capitulo=False, html=t, texto=t, nivel=0,
                azul=0, cinza=0, preto=len(t), vermelho=0, roxo=0)


def _base(tmp_path):
    con = db.conectar(tmp_path / "t.sqlite")
    st = types.SimpleNamespace(st_size=1, st_mtime=1)
    pars = [dict(_par("x" * 400), titulo=True, texto="Seção 1"), _par("a" * 400),
            dict(_par("x"), titulo=True, texto="Seção 2"), _par("b" * 400),
            dict(_par("x"), titulo=True, texto="Seção 3"), _par("c" * 200)]
    bibliografia.gravar(con, "livro/X", "livro", "X", 0, st, 1, pars, "2026-12-05")
    ids = [r[0] for r in con.execute("SELECT id FROM biblio_secao ORDER BY ordem")]
    con.execute("INSERT INTO giro_topico(id, titulo, obra, elegivel, giro, ultimo) VALUES (1, 'X', 'X', 1, 2, '2026-11-01')")
    con.executemany("INSERT INTO topico_secao VALUES (1, ?, 'titulo', 0.9)", [(i,) for i in ids])
    con.commit()
    return con, ids


def test_estudo_fora_do_plano_fecha_giro_e_nao_repete(tmp_path):
    con, (s1, s2, s3) = _base(tmp_path)
    atividade.registrar_leitura(con, s1, 3, quando="2026-12-03 10:00:00")       # rápida demais: não conta
    assert atividade.giros_implicitos(con, {1: "2026-11-01"}) == {}
    atividade.registrar_leitura(con, s1, 60, quando="2026-12-03 10:05:00")
    assert atividade.giros_implicitos(con, {1: "2026-11-01"}) == {}            # 40% do texto
    atividade.registrar_leitura(con, s2, 60, quando="2026-12-04 09:00:00")      # 80% ≥ 60%
    assert atividade.giros_implicitos(con, {1: "2026-11-01"}) == {1: ["2026-12-04"]}
    assert atividade.giros_implicitos(con, {1: "2026-12-04"}) == {}            # depois do giro, zera
    tops, _ = agenda.estado_topicos(con)
    t = next(x for x in tops if x["id"] == 1)
    assert t["giro_total"] == 3 and t["ultimo_total"] == "2026-12-04" and t["giros_livres"] == ["2026-12-04"]
    e = atividade.estado_secao(con, s1)
    assert e["exposicoes"] == 1 and e["ultima"] == "2026-12-03" and e["nivel"] == 1
