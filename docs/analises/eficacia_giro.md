# Eficácia dos giros

Gerado por `scripts/eficacia_giro.py` em 2026-12-05. Números completos em `desempenho/curso/eficacia_giro.json`.

## Conclusão
- Matéria nova passou de 10% para 50% das questões, e nela você está -13.5 p.p. em relação ao previsto (antes: -3.5). É a principal causa da queda recente em relação à turma.
- Efeito dos giros por tópico: inconclusivo (todos os intervalos de 95% incluem zero; 257 respostas depois de giro).
- Para medir a qualidade de cada revisão: registrar cada giro com data (e recall/avaliação) e a data de cada resposta. Para erro de ±0,25 em β (≈ ±5 p.p.) são precisas ≈ 2700 respostas depois de giro (hoje 257).

## Dados
- 3819 respostas de 69 simulados (151–223), 2022-08-11 a 2026-11-29, ligadas a 145 chaves de tópico de giro.
- 257 respostas vieram depois de pelo menos um giro do tópico.
- Data da prova = envio do cartão-resposta no site. Datas dos giros reconstruídas pela escala a partir do último giro da planilha (não há histórico).

## Sua posição em relação à turma ao longo do tempo
- Tendência: -0.18 ± 0.04 de θ por ano; depois do início dos giros (2026-07-27, 6 simulados): salto de -0.34 ± 0.15 (≈ -5.1 p.p.).
- Acerto real − previsto (dificuldade da turma e sua θ global), por período e tipo de matéria:

| Período | Tipo | n | % do período | Você | Previsto | Resíduo |
|---|---|---|---|---|---|---|
| 1: até jun/2025 | Matéria Antiga | 2395 | 76% | 83% | 81% | +2.5 |
| 1: até jun/2025 | Matéria Nova | 327 | 10% | 75% | 78% | -3.5 |
| 1: até jun/2025 | sem tópico | 433 | 14% | 86% | 81% | +5.6 |
| 2: jul/2025 ao início dos giros | Matéria Antiga | 836 | 71% | 81% | 83% | -1.5 |
| 2: jul/2025 ao início dos giros | Matéria Nova | 201 | 17% | 71% | 81% | -9.8 |
| 2: jul/2025 ao início dos giros | sem tópico | 134 | 11% | 79% | 82% | -3.0 |
| 3: depois do início dos giros | Matéria Antiga | 176 | 42% | 84% | 87% | -3.1 |
| 3: depois do início dos giros | Matéria Nova | 209 | 50% | 69% | 82% | -13.5 |
| 3: depois do início dos giros | sem tópico | 33 | 8% | 70% | 84% | -14.7 |

## Efeito do nº de giros acumulados
Comparado com o mesmo tópico sem giro, na mesma prova e com a mesma dificuldade.

| Giros antes da prova | Respostas | Efeito (p.p.) | β ± ep |
|---|---|---|---|
| 1–4 | 153 | -9.5 | -0.81 ± 0.71 |
| 5–8 | 46 | -5.6 | -0.46 ± 0.83 |
| 9–12 | 27 | -9.2 | -0.73 ± 0.89 |

Recência: β = -0.13 ± 0.12 por dobra de dias desde o último giro (log2) (negativo = esquece com o tempo).

## Tópicos: resíduo antes × depois do 1º giro
Resíduo = acerto − previsto (dificuldade + momento); encolhido. Mudança negativa = giro não está rendendo.

Só tópicos com ≥8 questões antes e depois.

| Tópico | n antes/depois | Antes | Depois | Mudança |
|---|---|---|---|---|
| NCA3 | 90/9 | +4 | -1 | -5 |
| L2180 | 64/8 | +4 | +1 | -3 |
| COLREG | 346/16 | +5 | +8 | +2 |
| NCA1 | 87/20 | -1 | +1 | +3 |
| METOC | 93/9 | +1 | +5 | +4 |
| PNA2 | 209/8 | -4 | +1 | +5 |

## Ressalvas
- Sem histórico de giros: as datas anteriores ao último são estimadas pela escala; atrasos e adiantamentos reais diluem o efeito.
- Tópicos no nível da obra cobrem vários capítulos; o efeito por tópico é mais fraco ali.
- Correlação, não experimento: você pode ter girado mais os tópicos em que já vinha melhorando.
- Para medir de verdade daqui em diante: gravar cada giro em `giro_evento` e a data em `resposta.data`.
