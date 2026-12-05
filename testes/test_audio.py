import os

import pytest

from pscpp import audio, db

TOPICOS = [
    (11, "N311 - Cap 2.44 e 2.45 - Certificado de Isenção de Praticagem x Lesta"),
    (103, "PNA - Teorias Momento x Elemento da Pá x Circulação"),
    (130, "N602- Objetivos de um VTS"),
    (200, "PSH - Cap 2.3.1"),
    (201, "Roteiro - Aterragem (consolidado)"),
    (202, "MET - Nevoeiro de Advecção"),
]


@pytest.fixture
def con(tmp_path):
    c = db.conectar(tmp_path / "x.sqlite")
    c.executemany("INSERT INTO giro_topico(id, titulo) VALUES (?, ?)", TOPICOS)
    c.commit()
    return c


def test_chave_ignora_acento_caixa_e_pontuacao():
    assert audio.chave("Navegação  - Cap. 2,3") == "NAVEGACAO CAP 2 3"


def test_ligador():
    ligar = audio.Ligador(TOPICOS)
    assert ligar("PSH - Cap 2.3.1") == 200
    assert ligar("psh - cap 2.3.1") == 200
    assert ligar("Roteiro - Aterragem (consolidado)") == 201
    assert ligar("11 - N311 - Cap 2.44 e 2.45") == 11
    assert ligar("130 - N602 - Finalidade de um VTS") == 130
    assert ligar("MET - Nevoeiro de Adveccao.") == 202
    assert ligar("103 - NCA - 2 Fases 4 Passos do Fundeio") is None   # número de outro tópico
    assert ligar("999 - PSH - Cap 2.3.1") == 200                       # número inexistente, nome exato
    assert ligar("MET - Nevoeiro") is None                             # parecido demais pouco: fica sem tópico
    assert ligar("MM 026 a 029 G 2") is None
    assert ligar("Rev 3 AIS") is None


def _arquivo(pasta, nome, tam=10):
    p = pasta / nome
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x" * tam)
    return p


def test_varrer(con, tmp_path):
    raiz = tmp_path / "Pilot"
    a = _arquivo(raiz / "Gravações", "PSH - Cap 2.3.1.m4a")
    b = _arquivo(raiz / "Gravações de Slides" / "sub", "130 - N602 - Finalidade de um VTS.mp3")
    _arquivo(raiz / "Gravações", "Voz 250529_110823.m4a")
    _arquivo(raiz / "Gravações", "notas.txt")
    lidos = []

    def dur(c):
        lidos.append(c)
        return None if c.endswith("110823.m4a") else 60.0

    r = audio.varrer(con, [raiz], ler_duracao=dur)
    assert (r["novos"], r["atualizados"], r["removidos"], r["total"]) == (3, 0, 0, 3)
    assert r["ligados"] == 2 and r["sem_duracao"] == 1 and r["horas"] == round(120 / 3600, 1)
    assert con.execute("SELECT topico FROM gravacao WHERE nome = ?", (a.name,)).fetchone()[0] == 200
    assert con.execute("SELECT pasta FROM gravacao WHERE nome = ?", (b.name,)).fetchone()[0] == str(b.parent)

    lidos.clear()
    r = audio.varrer(con, [raiz], ler_duracao=dur)
    assert (r["novos"], r["atualizados"], r["removidos"]) == (0, 0, 0) and lidos == []

    b.write_bytes(b"y" * 50)
    os.utime(b, (b.stat().st_atime, b.stat().st_mtime + 10))
    a.unlink()
    r = audio.varrer(con, [raiz], ler_duracao=dur)
    assert (r["novos"], r["atualizados"], r["removidos"], r["total"]) == (0, 1, 1, 2)
    assert lidos == [str(b)]
    assert con.execute("SELECT bytes FROM gravacao WHERE nome = ?", (b.name,)).fetchone()[0] == 50


def test_varrer_religa_quando_topicos_mudam(con, tmp_path):
    raiz = tmp_path / "Pilot"
    _arquivo(raiz, "TUG - Heeling Moment.m4a")
    assert audio.varrer(con, [raiz], ler_duracao=lambda c: 1.0)["ligados"] == 0
    con.execute("INSERT INTO giro_topico(id, titulo) VALUES (167, 'TUG - Heeling Moment')")
    assert audio.varrer(con, [raiz], ler_duracao=lambda c: 1.0)["ligados"] == 1


def test_ordem_de_pendentes(con):
    linhas = [("c:/agenda_tarde.m4a", 202, 10), ("c:/agenda_cedo.m4a", 201, 900), ("c:/ligado.m4a", 11, 5),
              ("c:/longo.m4a", None, 500), ("c:/curto.m4a", None, 20), ("c:/feito.m4a", None, 1)]
    con.executemany("INSERT INTO gravacao(caminho, topico, duracao_s) VALUES (?,?,?)", linhas)
    con.executemany("INSERT INTO agenda(calculado_em, dia, topico) VALUES (?,?,?)",
                    [("2026-12-05", "2026-12-07", 202), ("2026-12-05", "2026-12-06", 201),
                     ("2026-12-01", "2026-11-30", 202)])
    con.execute("INSERT INTO transcricao(caminho, texto) VALUES ('c:/feito.m4a', '')")
    assert audio.pendentes(con) == ["c:/agenda_cedo.m4a", "c:/agenda_tarde.m4a", "c:/ligado.m4a",
                                    "c:/curto.m4a", "c:/longo.m4a"]


def test_copias_identicas_sao_transcritas_uma_vez(con):
    con.executemany("INSERT INTO gravacao(caminho, nome, bytes, topico, duracao_s) VALUES (?,?,?,?,?)",
                    [("c:/slides/a.m4a", "a.m4a", 100, None, 9), ("c:/topicos/a.m4a", "a.m4a", 100, 200, 9),
                     ("c:/velho/a.m4a", "a.m4a", 99, None, 9)])
    assert audio.pendentes(con) == ["c:/topicos/a.m4a", "c:/velho/a.m4a"]
    con.execute("INSERT INTO transcricao(caminho, modelo, texto) VALUES ('c:/topicos/a.m4a', 'small', 'oi')")
    assert audio.pendentes(con) == ["c:/velho/a.m4a"]
    assert audio.copiar_gemeas(con, "c:/topicos/a.m4a") == 1
    assert con.execute("SELECT texto FROM transcricao WHERE caminho = 'c:/slides/a.m4a'").fetchone()[0] == "oi"
    assert audio.copiar_gemeas(con) == 0


def test_giro_seguinte_fica_fora_da_transcricao():
    from pscpp.audio import giro_seguinte
    for n in ["MM 001 a 004 G 1.m4a", "MM 271 F 1.m4a", "MM 120 a 127 G 99.m4a", "MM 089 a 092 G 1 velho.m4a",
              "Rev 1 - Resto - AIS 8.m4a", "Rev 2 N201 R21052025.m4a"]:
        assert giro_seguinte(n), n
    for n in ["MM 001 a 004 G 0.m4a", "MM 249 - F 0.m4a", "MM 045 a 047 R07052025.m4a",
              "10 - TUG - 5 Rebocadores 6 Quilhas.m4a", "Revisao NSH.m4a"]:
        assert not giro_seguinte(n), n


def test_transcricao_remota_reserva_e_recebe(tmp_path):
    from fastapi.testclient import TestClient
    from pscpp.web.app import criar_app
    pasta = tmp_path / "grav"; pasta.mkdir()
    (pasta / "001 - A.m4a").write_bytes(b"x" * 10)
    (pasta / "002 - B.m4a").write_bytes(b"y" * 20)
    dbp = tmp_path / "t.sqlite"
    con = db.conectar(dbp)
    for i, n in enumerate(["001 - A.m4a", "002 - B.m4a"]):
        con.execute("INSERT INTO gravacao(caminho, pasta, nome, bytes, duracao_s) VALUES (?,?,?,?,?)",
                    (str(pasta / n), str(pasta), n, 10 * (i + 1), 60 * (i + 1)))
    con.commit()
    c = TestClient(criar_app(dbp))
    a = c.get("/api/transcricao/remota/proxima").json()
    b = c.get("/api/transcricao/remota/proxima").json()
    assert a["gid"] != b["gid"]                       # reservada não sai de novo
    assert c.get("/api/transcricao/remota/proxima").json()["fim"]
    r = c.post(f"/api/transcricao/remota/{a['gid']}", json={"modelo": "large-v3-turbo", "idioma": "pt",
                                                             "segmentos": [[0, 1.5, " olá "]], "segundos": 3})
    assert r.json()["segmentos"] == 1
    t = con.execute("SELECT texto, modelo FROM transcricao").fetchone()
    assert tuple(t) == ("olá", "large-v3-turbo")
    assert "faster_whisper" in c.get("/remoto/trabalhador.py").text
