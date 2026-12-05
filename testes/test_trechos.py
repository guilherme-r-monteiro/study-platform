"""R1 · janelas das transcrições no índice de busca (incremental)."""
import pytest

from pscpp import db, trechos
from apoio import embed_falso, gravacao, indice_tmp


def segs(n, dur=10, palavra="vento"):
    return [[k * dur, (k + 1) * dur, f"{palavra} trecho {k}"] for k in range(n)]


def test_janelas_de_cobrem_tudo_com_sobreposicao():
    js = trechos.janelas_de(segs(20))           # 200 s em segmentos de 10 s
    assert js[0][:2] == (0, 50) and js[1][0] == 30   # ≥45 s; próxima 30 s depois
    assert js[-1][1] == 200                          # termina no fim
    assert all(b[0] < a[1] for a, b in zip(js, js[1:]))  # sobreposição
    assert trechos.janelas_de([]) == []
    assert trechos.janelas_de([[0, 100, "longo"], [100, 200, "outro"]]) == [(0, 100, "longo"), (100, 200, "outro")]


@pytest.fixture
def bases(tmp_path):
    con = db.conectar(tmp_path / "p.sqlite")
    ix = indice_tmp(tmp_path / "ix.sqlite")
    return con, ix


def test_atualizar_incremental_e_copias(bases):
    con, ix = bases
    gravacao(con, "MET - Nevoeiro.m4a", segs(12, palavra="nevoeiro advecção"), pastas=("A", "B", "C"))
    novas = trechos.atualizar_janelas(con, ix, embed_falso, aviso=None)
    assert novas == ["met - nevoeiro.m4a|1000"]                    # 3 cópias = 1 gravação
    n = con.execute("SELECT COUNT(*) FROM janela").fetchone()[0]
    assert n > 0 and ix.execute("SELECT COUNT(*) FROM gravacao_trechos WHERE tipo = 'gravacao'").fetchone()[0] == n
    assert trechos.atualizar_janelas(con, ix, embed_falso, aviso=None) == []   # nada reprocessado
    # transcrição refeita: as janelas da gravação são recalculadas
    con.execute("UPDATE transcricao SET criado_em = '2026-12-02', segmentos = '[[0, 50, \"maré\"]]'")
    con.commit()
    assert len(trechos.atualizar_janelas(con, ix, embed_falso, aviso=None)) == 1
    assert con.execute("SELECT COUNT(*) FROM janela").fetchone()[0] == 1
    assert ix.execute("SELECT COUNT(*) FROM gravacao_trechos_fts").fetchone()[0] == 1


def test_busca_devolve_trecho_com_tempo(bases):
    con, ix = bases
    gravacao(con, "A.m4a", segs(10, palavra="rebocador proa"))
    gravacao(con, "B.m4a", segs(10, palavra="nevoeiro advecção"), bytes_=7)
    trechos.atualizar_janelas(con, ix, embed_falso, aviso=None)
    r = trechos.buscar(ix, "nevoeiro", 3, embed_falso)
    assert r and r[0][1] == "B.m4a" and r[0][2] == 0 and r[0][3] >= 45


def test_pipeline_automatico_so_r1_r2(monkeypatch, tmp_path):
    """Depois de cada lote: só janelas (R1) e cobertura (R2); questões e cards só quando pedidos."""
    chamadas = []
    monkeypatch.setattr(trechos, "ETAPAS", [(n, lambda con, ix, n=n, **k: chamadas.append(n)) for n in ("fontes", "questoes", "cards")])
    monkeypatch.setattr(trechos, "atualizar_janelas", lambda *a, **k: [])
    trechos.atualizar(con=object(), ix=object(), aviso=None)
    assert chamadas == ["fontes"]
    trechos.atualizar(con=object(), ix=object(), aviso=None, etapas=["fontes", "cards"])
    assert chamadas == ["fontes", "fontes", "cards"]
