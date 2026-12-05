# R7 · Plano de consolidação do acervo de gravações (relatório, 05/12/2026 11:28)

**Nada foi apagado, movido ou regravado.** Este é só o plano; executar qualquer parte exige OK explícito.

Método: grupos com mesmo nome e tamanho; hash de amostra (tamanho + 3 blocos de 256 KB: início, meio, fim); fica a cópia da pasta datada mais recente (AAAAMMDD no nome da pasta). Detalhe arquivo a arquivo: `desempenho\r7_plano.csv` (local).

| | arquivos | GB |
|---|---:|---:|
| Acervo varrido | 7.929 | 185.4 |
| Mantidos (1 por conteúdo) | 1.495 | 30.3 |
| **Cópias idênticas (liberaria)** | **6.434** | **155.0** |

- Nomes com mais de um tamanho (versões diferentes da mesma gravação, todas mantidas): 72.
- Grupos de mesmo nome e tamanho com conteúdo diferente pelo hash (mantidos todos): 2.
- Arquivos ilegíveis na hora do hash (mantidos): 0.

## Por pasta

| Pasta | arquivos | GB | cópias idênticas | GB liberáveis |
|---|---:|---:|---:|---:|
| Pilot 2024\Resumos 2020\Gravações de Slides\20260605 - Gravações de Todos os Slides | 559 | 12.2 | 538 | 12.0 |
| Pilot 2024\Resumos 2020\Gravações de Slides\20260508 - Gravações de Todos os Slides | 510 | 12.0 | 490 | 11.8 |
| Pilot 2024\Resumos 2020\Gravações de Slides\20260327 - Gravações de Todos os Slides | 464 | 11.6 | 458 | 11.6 |
| Pilot 2024\Resumos 2020\Gravações de Slides\20260501 - Gravações de Todos os Slides | 489 | 11.5 | 482 | 11.4 |
| Pilot 2024\Resumos 2020\Gravações de Slides\20260225 - Gravações de Todos os Slides | 423 | 11.4 | 417 | 11.4 |
| Pilot 2024\Resumos 2020\Gravações de Slides\20260210 - Gravações de Todos os Slides | 417 | 11.3 | 415 | 11.3 |
| Pilot 2024\Resumos 2020\Gravações de Slides\20260126 - Gravações de Todos os Slides | 349 | 11.1 | 336 | 11.0 |
| Pilot 2024\Resumos 2020\Gravações de Slides\20251228 - Gravações de Todos os Slides | 289 | 10.6 | 281 | 10.5 |
| Pilot 2024\Resumos 2020\Gravações de Slides\20260106 - Gravações de Todos os Slides | 303 | 10.7 | 302 | 10.2 |
| Pilot 2024\Resumos 2020\Gravações de Slides\20251105 - Gravações de Todos os Slides | 276 | 10.3 | 264 | 9.5 |
| Pilot 2024\Resumos 2020\Gravações de Slides\20250908 - Gravações de Todos os Slides | 269 | 10.0 | 265 | 9.3 |
| Pilot 2024\Resumos 2020\Gravações de Slides\20260410 - Gravações de Todos os Slides | 422 | 8.6 | 417 | 8.6 |
| Pilot 2027\Resumos 2020\Gravações\20261119 - Gravações de Tópicos | 703 | 7.4 | 687 | 7.2 |
| Pilot 2027\Resumos 2020\Gravações\20200925 - Gravações de Tópicos | 636 | 6.9 | 598 | 6.6 |
| Pilot 2024\Resumos 2020\Gravações de Slides\20260522 - Gravações de Todos os Slides | 174 | 3.8 | 174 | 3.8 |
| Pilot 2024\Resumos 2020\Gravações de Slides\Arquivos Gravação Matriz | 162 | 3.8 | 162 | 3.8 |
| Pilot 2024\Arquivo Morto\20240711 - Gravações de Todos os Slides | 244 | 7.3 | 93 | 2.5 |
| Pilot 2024\Resumos 2020\Gravações de Slides\Arquivos Gravação Revisão 1 | 36 | 1.4 | 36 | 1.4 |
| Pilot 2027\Resumos 2020\Gravações\20260611 - Gravações de Todos os Slides | 291 | 10.7 | 10 | 0.9 |
| Pilot 2027\Resumos 2020\Gravações\Arquivos Gravação Matriz | 162 | 3.8 | 9 | 0.1 |
| Pilot 2027\Resumos 2020\Gravações\20261204 - Gravações de Tópicos | 715 | 7.5 | 0 | 0.0 |
| Pilot 2027\Resumos 2020\Gravações\Arquivos Gravação Revisão 1 | 36 | 1.4 | 0 | 0.0 |

Pastas em que **todos** os arquivos são cópias idênticas de outra pasta: 3
- Pilot 2024\Resumos 2020\Gravações de Slides\20260522 - Gravações de Todos os Slides
- Pilot 2024\Resumos 2020\Gravações de Slides\Arquivos Gravação Matriz
- Pilot 2024\Resumos 2020\Gravações de Slides\Arquivos Gravação Revisão 1

## Próximo passo (só com OK)

1. Conferir o CSV (coluna `mantida` diz onde fica a cópia que sobra).
2. Escolher: apagar as cópias idênticas, ou zipar as pastas datadas inteiras num disco externo antes de apagar.
3. Depois de qualquer mudança: `python -m pscpp.audio varrer` (as cópias somem do banco; transcrições e cards são por gravação única e não se perdem).
