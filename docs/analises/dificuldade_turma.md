# Dificuldade da turma × desempenho

Gerado por `scripts/dificuldade.py` em 2026-12-05. Dados: `desempenho/curso/` (local) e `desempenho/desempenho.sqlite`. Números completos em `desempenho/curso/dificuldade.json`.

## Método
- 5151 questões com % de acerto da turma e resposta sua, simulados 149–223 (75 simulados).
- Rasch (1PL): P(acerto) = σ(θ − b). Dificuldade b vem do % da turma, corrigido pela dispersão da turma (s = 1.287; ajustado ao DP das notas de 71 simulados).
- Sua habilidade: θ = 1.116 ± 0.038 (turma = 0). Nessas questões você acertou 81%; a turma, 60%.
- Por tópico, desvio δ (encolhido, τ = 0.651): δ < 0 = erra mais do que sua θ prevê.
- Ganho = peso do tópico nos simulados × (acerto previsto − acerto estimado) × 100 = pontos a cada 100 questões.

## Conclusão
- Seus erros por quintil de dificuldade (1 = mais difícil para a turma): 45%, 23%, 16%, 11%, 6%.
- Corrigir as 15 maiores lacunas rende ≈ +1.2 p.p. na prova simulada: a margem em tópicos fáceis para a turma é pequena; o grosso dos pontos perdidos está nas questões difíceis para todos.

Validação (questões em quintis do % da turma):

| Quintil | % turma | Você | Previsto |
|---|---|---|---|
| 1 | 2%–47% | 57% | 60% |
| 2 | 47%–57% | 78% | 77% |
| 3 | 57%–65% | 85% | 84% |
| 4 | 65%–74% | 90% | 89% |
| 5 | 74%–100% | 95% | 94% |

## Top 15 lacunas (item do edital, nível 1)

| # | Item | n | Turma | Você | Previsto | δ ± ep | Ganho/100q |
|---|---|---|---|---|---|---|---|
| 1 | II.29 Operação de fundeio e utilização de aparelhos de fundear e s | 70 | 60% | 68% | 82% | -0.72 ± 0.26 | 0.15 |
| 2 | VI.1 Vocabulário padrão de navegação marítima | 113 | 60% | 74% | 81% | -0.41 ± 0.22 | 0.14 |
| 3 | III.22 Utilização e interpretação de cartas Náuticas | 51 | 55% | 57% | 77% | -0.87 ± 0.28 | 0.13 |
| 4 | I.2 Propulsão do Navio e Propulsores | 48 | 52% | 65% | 74% | -0.41 ± 0.29 | 0.10 |
| 5 | I.5 Resistências do Navio e Métodos para sua Obtenção | 70 | 59% | 72% | 81% | -0.47 ± 0.26 | 0.09 |
| 6 | II.10 Trabalhos marinheiros | 62 | 55% | 67% | 76% | -0.45 ± 0.27 | 0.09 |
| 7 | II.1 Governo dos navios de um ou mais hélices e um ou dois lemes | 136 | 61% | 78% | 82% | -0.21 ± 0.21 | 0.08 |
| 8 | I.6 Propulsão do Navio e Propulsores | 113 | 58% | 75% | 80% | -0.26 ± 0.22 | 0.06 |
| 9 | II.27 Classificação dos cabos de reboque e de amarração | 85 | 56% | 74% | 78% | -0.23 ± 0.24 | 0.06 |
| 10 | II.20 O governo e a condução de modernos navios em áreas portuária | 152 | 61% | 80% | 82% | -0.14 ± 0.21 | 0.06 |
| 11 | III.30 Navegação radar ARPA | 66 | 62% | 77% | 83% | -0.33 ± 0.29 | 0.05 |
| 12 | V.11 Ventos | 27 | 60% | 67% | 80% | -0.57 ± 0.39 | 0.04 |
| 13 | III.4 Navegação de segurança | 18 | 62% | 70% | 81% | -0.43 ± 0.45 | 0.03 |
| 14 | VII.7 Economia Marítima e Amazônia Azul | 13 | 57% | 38% | 76% | -1.10 ± 0.47 | 0.03 |
| 15 | II.11 Amarração | 7 | 58% | 43% | 80% | -0.73 ± 0.52 | 0.02 |

Soma dos ganhos do top 15: 1.1 pontos/100q. Itens-folha: `topicos.edital` no JSON.

## Top 10 por obra|seção

| Obra|seção | n | Turma | Você | Ganho/100q |
|---|---|---|---|---|
| AN|Cap 12 | 42 | 52% | 43% | 0.14 |
| AN|Cap 8 | 68 | 54% | 64% | 0.12 |
| SMCP | 106 | 60% | 75% | 0.12 |
| TUG|Cap 7 | 42 | 51% | 59% | 0.07 |
| AN|Cap 1 | 73 | 63% | 76% | 0.06 |
| NCA1|Cap 2 | 37 | 58% | 65% | 0.05 |
| PNA2|Seção 1 | 49 | 60% | 73% | 0.04 |
| SFTM|Cap 8 | 38 | 61% | 71% | 0.04 |
| SFTM|Cap 1 | 78 | 66% | 82% | 0.04 |
| PNA2|Seção 2 | 15 | 58% | 51% | 0.03 |

## Simulação (20.000 provas de 70 questões)

| | Média | P10 | P90 |
|---|---|---|---|
| Hoje | 81% | 76% | 87% |
| Top 15 corrigidos | 83% | 77% | 89% |

Ganho médio: +1.2 p.p.

## Ressalvas
- A turma do curso não é a concorrência da prova; b mede dificuldade relativa a ela.
- Sua θ usa todo o histórico; se você melhorou, o previsto para tópicos antigos fica subestimado.
- Questões são classificadas em um único item do edital (algumas com confiança baixa).
- Pesos = frequência nos simulados do curso, não na prova real.
- 1PL ignora chute e discriminação diferente entre questões.
