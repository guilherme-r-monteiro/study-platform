# Piloto da Base PSCPP – Simulado 223

*04/12/2026. Três sessões novas do Claude, sem gabarito e sem nada desta conversa, responderam às 13 questões do simulado 223 que vêm das 4 fontes ingeridas. Elas só podiam usar a base (`scripts\search.py` e o texto convertido em `fontes\`). A regra era: sem evidência na base, responder "NÃO ENCONTRADO".*

**Fontes do piloto:** escolhidas porque correspondem a 4 dos seus 17 erros no simulado 223.
- PSH (Bertram), 381 págs.
- PNA vol. II, 341 págs.
- Nayak TPPM, original e tradução, 307 págs. cada
- Hensen TUG 4ª ed., 339 págs.

Ingestão: cerca de 10 min. Índice: 7.786 trechos.

## ✅ Conferência com o gabarito oficial (`Gabarito_Comentado_223.pdf`, 04/12/2026)

| Q | Fonte | Você | IA | Gabarito | Página citada no gabarito | Página citada pela IA |
|---|---|---|---|---|---|---|
| **2** | PSH | ❌ | **C** | **C** ✅ | Sec. 2.3.1, 2.3.4, 2.3.5 – p. 48, 52, 55 | Sec. 2.3.4/2.3.5 – PDF ~p.51–57 (página impressa não identificada) |
| **4** | PNA II | ❌ | **E** | **E** ✅ | Sec. 10.8 – p. 236–237 | impressa 236–237 ✔ |
| **8** | TPPM | ❌ | **D** | **D** ✅ | Cap. 16 – Baltic Moor | Cap. 16, PDF p.228–230 ✔ |
| **31** | TUG | ❌ | **B** | **B** ✅ | Sec. 4.2.2 – p. 105 | impressa 105 ✔ |
| 15 | TPPM | ✅ | D | D ✅ | Cap. 5 | PDF p.74–76 |
| 29 | TPPM | ✅ | C | C ✅ | Cap. 14 – p. 298 | PDF p.195 (o PDF não usa a paginação do livro impresso) |
| 32 | TPPM | ✅ | A | A ✅ | Cap. 5 | PDF p.70–71 |
| 39 | TUG | ✅ | B | B ✅ | Sec. 3.2.2 – p. 86–87 | impressa 86–87 ✔ |
| 45 | TUG | ✅ | D | D ✅ | Sec. 6.2.3 – p. 151 e 153 | impressa 151 e 153 ✔ |
| 47 | PNA II | ✅ | D | D ✅ | Sec. 4.2, 4.3, 4.5 – p. 15, 16, 17, 22 | impressa 16, 17, 22–23 ✔ |
| 57 | TUG | ✅ | A | A ✅ | Sec. 7.5.2 – p. 189 e 191 | impressa 189 e 191 ✔ |
| 66 | PSH | ✅ | C | C ✅ | Sec. 2.1 – p. 43–44 | impressa 42–43 (≈) |
| 43 | PNA **III** | ✅ | *não encontrado* | A | Cap. IX – p. 270, 272, 273 | — (volume III fora da base) |

**Placar: 12 de 12 respondidas corretamente (100%), inclusive os 4 erros seus.** A 13ª foi uma abstenção correta: o gabarito confirma que a fonte é o PNA vol. III, que ainda não está na base. Nas questões com página impressa identificável, as páginas citadas pela IA **coincidem com as do gabarito** em 7 casos e diferem em 1 a 2 páginas no PSH (Q66).

> Ressalva: são 13 questões de um único simulado e de 4 fontes com texto nativo (bom para a busca). É um sinal forte, mas ainda não uma medida estatística. Os casos difíceis virão com PDFs escaneados, tabelas, fórmulas e questões de cálculo.

## Resultado (antes do gabarito)

| Q | Fonte | Você | Resposta da IA | Evidência decisiva (página do PDF; impressa quando há) | Confere com a sua anotação? |
|---|---|---|---|---|---|
| **2** | PSH | ❌ errou | **(c)** | Seção 2.3.5 *Panel methods*: "main problems… Kutta condition… velocity and pressure fields" (PDF ~p.56–57); (e) é desvantagem do RANSE (p.51) | Você anotou "Cap 2.3.1, 2.3.4 e 2.3.5, pg 48, 52, 55". **Mesmas seções** |
| **4** | PNA | ❌ errou | **(e)** | "hull efficiency elements are changed, the thrust-deduction fraction being much reduced" (PNA2 p.246, **impressa 237**) | Você anotou "pg 236 a 237". **Mesmas páginas** |
| **8** | TPPM | ❌ errou | **(d)** | "strong onshore weather… fast pace towards the jetty… Baltic mooring… if tugs are not available" (p.230) | Você anotou "Cap 16 – Amarração Báltica". **Mesmo trecho** |
| **31** | TUG | ❌ errou | **(b)** | "The smaller the distance CT in relation to PT the better…" (p.118, **impressa 105**) | Você anotou "PT/CT". **Mesmo tema** |
| 15 | TPPM | ✅ | (d) | "If the actual observable set… more than the maximum tolerable set… should not attempt to enter" (p.74) | — |
| 29 | TPPM | ✅ | (c) | "regular start and stop consumes pressure on the starting air bottles…" (p.195) | — |
| 32 | TPPM | ✅ | (a) | "points where the vessel may anchor are required to be marked on the route" (p.70) | — |
| 39 | TUG | ✅ | (b) | "interaction forces and turning moments, are negated" (p.99, impressa 86) | — |
| 45 | TUG | ✅ | (d) I e V | "Speeds up to five knots are quite normal…"; "stream lines diverge… pressure increases" (p.166 / 164) | — |
| 47 | PNA | ✅ | (d) F-F-V-V-F | Divergentes: V cos θ; perturbação simétrica com **pico** na proa e popa; cúspides decaem **menos** (PNA2 p.26–33) | — |
| 57 | TUG | ✅ | (a) | "essentially have the same strength as a three strand rope" (p.204, impressa 191) | — |
| 66 | PSH | ✅ | (c) | "For large ships, blade numbers of four to seven are typical…" (p.46) | — |
| 43 | PNA | ✅ | **NÃO ENCONTRADO** | O tema é PNA **vol. III** (Controllability), que ainda não está na base: o PDF é escaneado e precisa de OCR | — |

**Para você conferir:** compare a coluna "Resposta da IA" com o gabarito comentado do 223 quando ele sair. Em 12 das 13 questões a IA respondeu com citação. Na 13ª ela **se recusou a chutar**, que é exatamente o comportamento desejado. Conferi por amostragem 4 citações direto no texto convertido (Q4, Q8, Q31, Q66), e as frases existem nas páginas indicadas.

## IA × seu processo manual
| | Você (manual) | Base + IA |
|---|---|---|
| Achar o trecho que resolve a questão errada | Volta ao PDF ou slide e procura a página | Segundos. Nos 4 erros, a IA chegou às **mesmas seções e páginas** que você anotou |
| Justificar cada alternativa | Normalmente só a correta | As 5 alternativas, cada uma com o detalhe trocado pela banca ("espaçadas" × "frequentes", 2,7 × 3,7, "passadiço" × "proa e popa", "face" × "dorso", "trim" × "rumo") |
| Quando o material falta | — | Responde "não encontrado" em vez de inventar |

Essas "trocas de detalhe" são o padrão da banca. Elas viram matéria-prima para o guia de estilo e para gerar questões novas.

## Problemas encontrados (corrigir na Fase 1)
1. **Página impressa:** o índice grava o "rótulo" do PDF, que em alguns livros é só o número do PDF em algarismos romanos (TUG p.118 → "cxviii"). A página impressa real está no cabeçalho do texto (TUG p.118 = 105; PNA2 p.246 = 237). → Extrair a página impressa do cabeçalho ou rodapé.
2. **PDFs em duas colunas** (TUG) e figuras no meio do texto: alguns trechos ficaram fora de ordem. Exemplo: um item da lista de desvantagens do *push-pull* foi parar na página seguinte. → Testar a extração por blocos ou layout (pymupdf4llm/Docling) nesses livros.
3. **A busca por palavra exata foi a mais eficaz.** Os agentes resolveram quase tudo com termos literais do livro. A busca por significado errou em um caso (Q39). → Manter as duas e, na Fase 3, incluir uma etapa de "traduzir a questão para os termos do livro" antes de buscar.
4. **PNA vol. III escaneado** (435 págs.) → OCR completo, que roda sozinho por cerca de 1 h.
5. **Fórmulas** (θ, σ, V²/gL) se perdem na conversão do PNA2. Não afetou as respostas, mas afetará as questões de cálculo.
6. **PSH1 e PSH2 eram o mesmo PDF**, ingerido uma vez só.
7. **Disco:** restam ~4,6 GB livres no C:. A bibliografia inteira cabe (o texto ocupa pouco), mas o modelo de embeddings e o OCR pedem folga. Os 179 GB de cópias de áudio são o lugar óbvio para liberar espaço.
