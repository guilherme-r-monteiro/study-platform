# F3 – Teste da base (04/12/2026)

Gerado a partir de `scripts/teste_extrair.py`, `scripts/teste_busca.py` e `scripts/teste_pontuar.py`. Os dados de teste ficam em `questoes/teste/`, fora do git, porque contêm questões do curso.

## Conjunto de teste
- **2.365 questões** extraídas dos 65 Gabaritos Comentados, com gabarito oficial e referência.
- **241** citam uma obra que está na base:
  - PNA2: 106
  - TUG: 101
  - NCA3 (Miguens, vol. III): 29
  - A960: 5
- As matérias novas de 2027 quase não aparecem nos gabaritos, porque são novas. Por isso o teste mede sobretudo PNA2, TUG e NCA3. As fontes novas foram conferidas na F1 (relatório de ingestão) e voltarão a ser testadas pelas questões geradas na F4.
- Página comparável só quando a edição bate:
  - PNA2: 3ª edição, a mesma da base
  - TUG: 4ª edição, só 14 questões
  - NCA3: por capítulo, porque os gabaritos usam a paginação contínua do livro antigo

## 1. Busca automática (enunciado em português, sem tradução)
| Obra | Questões | Obra certa entre os 8 primeiros (busca aberta) | Página certa entre os 8 primeiros (busca filtrada na obra) |
|---|---:|---:|---:|
| PNA2 | 106–121 | 79% | 84% |
| TUG | 101–118 | 84% | 79% (14 comparáveis) |
| NCA3 | 29 | 100% | 100% (por capítulo) |
| **Total** | 280 | **82%** | **86%** (125/146) |

## 2. Resposta completa por agentes independentes (amostra de 48)
Quatro agentes, cada um com 12 questões. Cada agente viu só o enunciado e a base, sem acesso ao gabarito.

| Medida | Resultado | Meta |
|---|---|---|
| **Acerto em todas as respondidas** | **36/36 (100%)** | ≥ 90% ✅ |
| Página ou capítulo citado igual ao do gabarito (onde comparável) | 21/23 (91%) | ≥ 80% ✅ |
| Trecho citado conferido automaticamente na página citada | 34/36 (94%). Os outros 2 foram conferidos à mão: estão na página, mas a extração perdeu os símbolos das fórmulas (σ, p₀) | 100% ✅ |
| Respostas erradas ou sem trecho verificável | **0** | 0 ✅ |
| Abstenções | 10 corretas (PNA III, Miguens I/II, EROG, BTM fora da base; 1 questão dependia de figura) e 2 indevidas (ver abaixo) | baixa |

**Meta para liberar a F4: atingida.**

## Pontos fracos encontrados e o que foi feito
1. **Miguens:** um agente achou que "Cap. 42" era do vol. I e se absteve. A NCA3 é o vol. III, com os capítulos 34 a 47.
   - Regra adicionada ao `CLAUDE.md`.
2. **Edição diferente:**
   - Uma questão cita um trecho da reimpressão de 2010 do Miguens que não existe na edição da base. A abstenção foi correta.
   - Os gabaritos que citam TUG 2ª/3ª ed. tinham texto igual ao da 4ª ed. na amostra.
3. **Fórmulas do PNA2:** a extração em duas colunas perde símbolos matemáticos.
   - Regra adicionada: quando a fórmula importa, abrir a página no PDF.
4. **Referência vazia no gabarito (285 questões):** inferir a obra pelo enunciado errou.
   - Essas questões ficam fora da medida de página.
5. **Método:** os agentes acharam o trecho na 1ª ou 2ª tentativa com Grep literal no `fontes\*.md`. A busca híbrida serviu para confirmar ausência e para temas descritos com outras palavras.

## Obras fora da base mais citadas nos gabaritos (para a F7)
| Obra | Questões |
|---|---:|
| NORMAMs antigas (01, 02, 08, 12, 26…) | 289 |
| RIPEAM | 171 |
| Arte Naval | 162 |
| Meteorologia e Oceanografia – Usuário Navegante | 137 |
| Miguens vol. I/II | 128 |
| BTM – Bridge Team Management | 109 |
| PNA vol. III – Controlabilidade | 97 |
| LESTA/RLESTA | 64 |
| Squat & Interaction (NI) | 61 |
| Rebocadores Portuários (CONAPRA) | 56 |
| SMCP / A.918 | 52 |
| Naval Shiphandling | 42 |
