import types

from pscpp import bibliografia, matriz, nivel2, trechos
from pscpp import db
from apoio import embed_falso, gravacao, indice_tmp

TEXTO_LIDO = "o rebocador empurra a proa do navio contra a corrente durante a atracação no porto"
TEXTO_OUTRO = "a meteorologia tropical apresenta ciclones intensos com ventos fortíssimos sobre oceano"


def _par(t, titulo=False):
    return dict(slide=1, titulo=titulo, capitulo=False, html=t, texto=t, nivel=0,
                azul=0, cinza=0, preto=len(t), vermelho=0, roxo=0)


def test_transcricao_confirma_paragrafo_e_liga_topico(tmp_path):
    con = db.conectar(tmp_path / "t.sqlite")
    ix = indice_tmp(tmp_path / "ix.sqlite")
    st = types.SimpleNamespace(st_size=1, st_mtime=1)
    bibliografia.gravar(con, "livro/TUG", "livro", "TUG", 0, st, 1,
                        [_par("Atracação com rebocador", True), _par(TEXTO_LIDO), _par("Ciclones", True), _par(TEXTO_OUTRO)],
                        "2026-12-05")
    con.execute("INSERT INTO giro_topico(id, titulo, obra) VALUES (7, 'TUG - Atracação com rebocador', 'TUG')")
    gravacao(con, "07 - TUG atracação.m4a", [[0, 50, TEXTO_LIDO]], topico=7, obra="TUG")
    con.execute("INSERT OR REPLACE INTO parametro(chave, valor) VALUES ('limite_coberto', '0.6')")
    con.commit()
    trechos.atualizar(con, ix, embed_falso, aviso=None, etapas=("secoes",))
    s1, s2 = [dict(r) for r in con.execute("SELECT id, ouvido, gravado, chars FROM biblio_secao ORDER BY ordem")]
    assert s1["ouvido"] == len(TEXTO_LIDO) and s1["gravado"] == len(TEXTO_LIDO)
    assert s2["ouvido"] == 0
    d = matriz.secao(con, s1["id"])
    assert d["gravacoes"] and d["paragrafos"][1]["ouvido"] and d["topicos"][0]["id"] == 7
    assert [s["id"] for s in matriz.secoes_do_topico(con, 7)][0] == s1["id"]
