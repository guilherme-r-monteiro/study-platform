from pscpp.questoes import fluir, separar_alternativas


def test_alternativas_com_marcador():
    e, a = separar_alternativas("Qual?\n(a) um\n(b) dois\n(c) três\n(d) quatro\n(e) cinco")
    assert e == "Qual?" and a == {"A": "um", "B": "dois", "C": "três", "D": "quatro", "E": "cinco"}


def test_alternativas_formato_pdf_espaco_a_esquerda():
    t = "O comandante ordenou\nao timoneiro:\n Steady.\n Midships.\n Nothing to\nstarboard.\n Hard a port.\n Meet her."
    e, a = separar_alternativas(t)
    assert e == "O comandante ordenou ao timoneiro:"
    assert a["C"] == "Nothing to starboard." and a["E"] == "Meet her."


def test_sem_alternativas_devolve_texto():
    assert separar_alternativas("só enunciado\nem duas linhas") == ("só enunciado em duas linhas", {})


def test_fluir_mantem_itens():
    assert fluir("Julgue:\nI - primeira\nafirmativa.\nII - segunda.") == "Julgue:\nI - primeira afirmativa.\nII - segunda."
