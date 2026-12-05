"""Caminhos e parâmetros padrão. Os parâmetros do algoritmo também ficam na tabela `parametro`, que manda sobre
estes valores quando preenchida (assim uma mudança de parâmetro fica registrada no banco)."""
import datetime
import json
import os
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]           # Base_PSCPP
PILOT = BASE.parent                                   # pasta Pilot (materiais pessoais)
DB = Path(os.environ.get("PSCPP_DB") or BASE / "desempenho" / "desempenho.sqlite")  # PSCPP_DB: banco alternativo (testes)
PLANILHA = PILOT / "Pilot 2027" / "20260728-Gestão de Exercícios Simulados e Provas.xlsx"
CATALOGO = BASE / "catalogo.json"
SIMULADOS_IA = BASE / "questoes" / "simulados_gerados"
MODELOS_WHISPER = BASE / "indice" / "modelos" / "whisper"
PORTA = int(os.environ.get("PSCPP_PORTA") or 8765)

PADRAO = {
    "data_prova": "2027-11-15",              # nov/2027 (data exata ainda não publicada)
    # fator sobre a sua escala de giros, pela faixa de acerto do tópico: [limite inferior, fator]
    "fatores": [[0.85, 2.0], [0.70, 1.0], [0.55, 0.7], [0.0, 0.5]],
    # active recall do último giro (fração lembrada antes de revisar): [limite inferior, fator]
    "fatores_recall": [[1.0, 1.6], [0.8, 1.2], [0.6, 0.8], [0.4, 0.5], [0.0, 0.3]],
    "avaliacao_giro": {"dificil": 0.8, "bom": 1.0, "facil": 1.2},   # multiplica o fator do recall
    "peso_recall": 0.7,                      # fator = 0,7 × recall × avaliação + 0,3 × fator do acerto
    # dificuldade da turma (pscpp/dificuldade.py): intervalo × exp(meio·δ) limitado; prioridade separa
    # "difícil para todos" (1 − previsto) de "lacuna" (previsto − acerto), com pesos próprios
    "dificuldade_intervalo": {"meio": 0.5, "min": 0.6, "max": 1.4},
    "peso_dificil": 1.0,
    "peso_lacuna": 1.5,
    "peso_materia_nova": 1.5,                # tópicos "Matéria Nova": 50% das questões nos simulados 218–223
    # "% da prova" no Desempenho: fatia das questões SP com peso 0,5^(simulados atrás ÷ meia-vida), para refletir
    # a prova de agora (matéria nova) e não o histórico inteiro; 0 = todos os simulados com o mesmo peso
    "peso_meia_vida_simulados": 4,
    "teto_intervalo_frac": 0.15,             # intervalo máximo = 15% dos dias que faltam para a prova
    "min_respostas_capitulo": 5,             # abaixo disso usa o acerto da obra
    "min_respostas_obra": 5,                 # abaixo disso o tópico fica "sem dados"
    "capacidade_dia": None,                  # giros por dia na projeção; None = média dos últimos 28 dias
    "dias_projecao": 14,
    "pastas_audio": [str(PILOT)],
    "transcricao_auto": True,
    # R2: cosseno mínimo entre janela de gravação e passagem do livro para contar como "coberto";
    # recalibrado pelos pares conferidos na plataforma (cobertura.calibrar)
    "limite_coberto": 0.6,
    # R3: cosseno mínimo entre a questão (enunciado + alternativa correta) e a janela para "a gravação cobre a questão"
    "limite_questao": 0.6,               # a plataforma transcreve as gravações em segundo plano (pausa no Acervo)
    # estudo fora do plano: fração do texto do tópico (caracteres das seções ligadas) exposta por leitura, gravação
    # ou card desde o último giro que conta como um giro (pscpp/atividade.py)
    "exposicao_giro": 0.6,
    # gravações feitas no leitor (pscpp/gravar.py); fica dentro de pastas_audio para a varredura mantê-las
    "pasta_gravacoes_leitor": str(PILOT / "Pilot 2027" / "Gravações Plataforma"),
    # leitura conta como exposição a partir deste ritmo (caracteres por segundo; 40 ≈ leitura corrida rápida)
    "leitura_cps_max": 40,
}


def obter(con, chave):
    """Parâmetro: valor gravado na tabela `parametro` ou o padrão acima."""
    try:
        r = con.execute("SELECT valor FROM parametro WHERE chave = ?", (chave,)).fetchone()
    except Exception:
        r = None
    return json.loads(r[0]) if r else PADRAO.get(chave)


def hoje():
    return datetime.date.today()
