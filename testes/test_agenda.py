import datetime

from pscpp import agenda, giros

ESCALA = {1: 1, 2: 1, 3: 1, 4: 1, 5: 4, 6: 8, 7: 10, 8: 15, 9: 20}
FATORES = [[0.85, 2.0], [0.70, 1.0], [0.55, 0.7], [0.0, 0.5]]


def test_fator_por_faixa():
    assert agenda.fator(0.90, FATORES) == 2.0
    assert agenda.fator(0.85, FATORES) == 2.0
    assert agenda.fator(0.75, FATORES) == 1.0
    assert agenda.fator(0.60, FATORES) == 0.7
    assert agenda.fator(0.30, FATORES) == 0.5
    assert agenda.fator(None, FATORES) == 1.0


def test_escala_alem_da_tabela_usa_ultimo_valor():
    assert agenda.dias_escala(5, ESCALA) == 4
    assert agenda.dias_escala(30, ESCALA) == 20


def test_intervalo_respeita_minimo_e_teto():
    # giro 9 (20 dias) forte -> 40, mas o teto com 100 dias até a prova é 15
    assert agenda.intervalo(9, 0.9, ESCALA, FATORES, 100, 0.15) == 15
    # giro 1 fraco -> 0,5 dia -> mínimo 1
    assert agenda.intervalo(1, 0.3, ESCALA, FATORES, 300, 0.15) == 1
    # giro 6 (8 dias) fraco 0,6 -> 5,6 -> 6
    assert agenda.intervalo(6, 0.6, ESCALA, FATORES, 300, 0.15) == 6


def test_prioridade_cresce_com_peso_erro_e_atraso():
    base, _ = agenda.prioridade(0.01, 0.8, 10, 10)
    assert agenda.prioridade(0.02, 0.8, 10, 10)[0] > base
    assert agenda.prioridade(0.01, 0.6, 10, 10)[0] > base
    assert agenda.prioridade(0.01, 0.8, 20, 10)[0] > base


def test_projecao_respeita_capacidade_e_reagenda():
    hoje = datetime.date(2026, 12, 5)
    itens = [dict(topico=i, giro=5, ultimo=hoje - datetime.timedelta(days=30), acerto_calc=0.6, peso=0.01 * (i + 1))
             for i in range(5)]
    plano = agenda.projetar(itens, hoje, 3, 2, ESCALA, FATORES, 300, 0.15)
    d0 = plano[hoje.isoformat()]
    assert len(d0["agendados"]) == 2 and d0["vencidos"] == 5
    # os de maior peso primeiro
    assert [a["topico"] for a in d0["agendados"]] == [4, 3]
    # quem entrou hoje não volta amanhã (intervalo de giro 7 com fator 0,7 = 7 dias)
    d1 = plano[(hoje + datetime.timedelta(days=1)).isoformat()]
    assert {a["topico"] for a in d1["agendados"]} == {2, 1}


def test_mapeamento_de_obra_e_capitulo():
    cat = [{"codigo": "AN", "pasta": "12"}, {"codigo": "PNA2", "pasta": "02"}, {"codigo": "PNA3", "pasta": "02"},
           {"codigo": "TUG", "pasta": "20"}, {"codigo": "TPPM", "pasta": "19"}]
    assert giros.mapear_obra("Arte Naval Cap 12 - Item 16", 12, cat) == ("AN", "prefixo")
    assert giros.mapear_obra("PNA - Cap 9 - Seção 14.3 - Efeitos de Escala", 2, cat)[0] == "PNA3"
    assert giros.mapear_obra("PNA - Tipos de Propulsores", 2, cat)[0] == "PNA2"
    assert giros.mapear_obra("TPPM - Cap 5 - Entrada de Canal", 30, cat)[0] == "TPPM"
    assert giros.capitulo("Arte Naval Cap 12 - Item 16", "AN") == "Cap 12"
    assert giros.capitulo("TUG - Item 7.5.3 Composição do Cabo", "TUG") == "Cap 7"
    assert giros.capitulo("PNA - Cap 9 - Seção 14.3", "PNA3") == "Seção 14"
    assert giros.capitulo("PNA - Cap 14.7 - Lemes", "PNA3") == "Seção 14"


def test_recall_manda_no_intervalo():
    from pscpp.agenda import fator_giro
    from pscpp.config import PADRAO as P
    args = (P["fatores"], ) 
    so_acerto = fator_giro(0.9, P["fatores"])
    assert so_acerto == 2.0  # sem recall: regra antiga
    alto = fator_giro(0.6, P["fatores"], 1.0, "facil", P["fatores_recall"], P["avaliacao_giro"], P["peso_recall"])
    baixo = fator_giro(0.95, P["fatores"], 0.2, "dificil", P["fatores_recall"], P["avaliacao_giro"], P["peso_recall"])
    assert alto > 1.2 > baixo  # recall alto com acerto médio espaça mais que recall baixo com acerto alto
    assert abs(alto - (0.7 * 1.6 * 1.2 + 0.3 * 0.7)) < 1e-9


def test_lacuna_passa_na_frente_de_dificil_para_todos():
    """Caso da spec: 65% num tópico em que a turma faz 45% (previsto ~70%, δ ≈ −0,1) não fica à frente de
    68% num tópico com previsto 82% (fundeio II.29, δ = −0,72)."""
    from pscpp import agenda
    dificil = agenda.carencia(0.65, 0.70, -0.1, 1.0, 1.5)
    lacuna = agenda.carencia(0.68, 0.82, -0.72, 1.0, 1.5)
    assert lacuna >= dificil
    assert agenda.lacuna(0.82, -0.72) > 0.1 and agenda.lacuna(0.8, 0.3) == 0
