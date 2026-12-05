from pscpp import livros


def _linhas(*spans):
    return [[{"text": t, "flags": f, "font": "Arial", "size": 9}] for t, f in spans]


def test_titulo_em_negrito_com_subtitulo_italico():
    assert livros._titulo("REGRA 5 Vigilância", _linhas(("REGRA 5", 20), ("Vigilância", 6)), 9)
    assert not livros._titulo("than 3 miles", _linhas(("than 3 miles", 20)), 9)  # rótulo de figura
    assert not livros._titulo("Toda embarcação deverá manter vigilância,", _linhas(("Toda", 4)), 9)


def test_pagina_ocr_separa_titulos_e_paragrafos_e_ignora_cabecalho_repetido():
    estado = {"cap": None}
    txt = ("Chapter 1: Forces\nWind forces\nThe wind acts on the hull and superstructure of the ship and the\n"
           "force grows with speed.\nShort end.\n12\n")
    p1 = livros._pagina_ocr(1, txt, estado)
    assert [p["titulo"] for p in p1][:2] == [True, True] and p1[0]["capitulo"]
    p2 = livros._pagina_ocr(2, "Chapter 1: Forces\nMore text about the wind.\n", estado)
    assert all(not p["capitulo"] for p in p2)  # cabeçalho corrente não abre capítulo de novo
    assert livros.RE_TITULO.match("Rule 19") and not livros.RE_TITULO.match("part of the drum")
