# Roteiro da Base PSCPP – versão 2 (04/12/2026)

Mudanças em relação à proposta original:
- Em vez da bibliografia inteira, entram **só as matérias novas** (conforme a marcação da planilha).
- Entra uma **base de tradução EN↔PT**.
- A meta final passa a ser **gerar simulados em PDF com a mesma estrutura dos Simulados Práticos**: caderno + gabarito comentado.

## 🎯 Objetivo final: um pedido, um simulado

Em qualquer sessão aberta na pasta `Base_PSCPP`, você pede em linguagem natural e recebe caderno e gabarito em PDF:

> "Crie um simulado de **20** questões, só de **TUG, MAS e REB**, usando apenas **Hensen e Clark**."
> "Simulado de **70** questões no padrão da prova, **todas as matérias novas**."
> "**10** questões dos itens do programa em que mais errei no último mês."

Isso vira uma **skill** (`.claude\skills\simulado\`) que traduz o pedido em parâmetros e chama o gerador:

| Parâmetro | Obrigatório? | Exemplos | Padrão |
|---|---|---|---|
| `n` | sim | 10, 20, 70 | — |
| `materias` | não | `TUG MAS REB`, `"Meteorologia"`, itens do Anexo 2-A (`item 19`) | todas as do escopo |
| `bibliografias` | não | restringir a `TUG CLARK`; ou "qualquer obra da matéria" | todas as obras indexadas das matérias pedidas |
| `escopo` | não | `novas` (matérias novas) · `completo` (toda a bibliografia indexada) | `novas` enquanto a F6 não estiver pronta |
| `distribuicao` | não | proporcional ao peso do Anexo 2-A · igual por matéria · manual (`TUG=8 MAS=6`) | proporcional |
| `foco` | não | `erros` (prioriza meus piores itens na planilha) · `inedito` (evita temas já cobrados nos simulados que tenho) | nenhum |
| `tipos` | não | correta / INCORRETA / I–V / V-F / cálculo | mistura no padrão da banca |
| `saida` | não | `pdf` (caderno + gabarito) · `so_gabarito` · `json` | `pdf` |

**Regras que a ferramenta sempre cumpre:**
- Só gera questão de matéria ou obra que **está na base**. Se você pedir algo não indexado, ela avisa e oferece ingerir.
- Se não houver trecho suficiente para N questões verificadas, ela entrega **menos questões e diz quantas e por quê**. Não completa com questões fracas.
- Cada simulado fica registrado (`questoes\simulados_gerados\NNN\`) com JSON, PDFs e o log da verificação, pronto para lançar o seu resultado na planilha.

## Fases

```
F0 Piloto ✅ → F1 Ingestão das matérias novas ✅ → F2 Base de tradução EN↔PT ✅ → F3 Teste da base ✅
     → F4 Gerador de questões (com gabarito) ✅ → F5 Serviço HTML → PDF (caderno + gabarito) ✅
     → F6 Skill "simulado" (pedido em linguagem natural) → F7 Expansão para a bibliografia completa
```

---

## F0 – Piloto ✅ (concluído em 04/12)
PSH, PNA II, TPPM e TUG ingeridos. No simulado 223: 12/12 corretas e 1 abstenção correta. Ver `piloto\Resultado_Piloto_Simulado223.md`.

## F1 – Ingestão da bibliografia das matérias novas ✅ (04/12/2026: 49 fontes, 7.303 págs., ver RELATORIO_INGESTAO.md)

**Critério:** a planilha marca cada questão de simulado (*Base Simulados*, coluna "Matéria Nova ou Antiga") e cada tópico de giro (*Giro de Tópicos*, coluna I). Entram as matérias marcadas majoritariamente como **"Matéria Nova"**. Lista extraída da planilha em 04/12, ordenada pela prioridade (acerto baixo primeiro):

| Pasta | Matéria (código da planilha) | Questões / acerto | Situação |
|---|---|---|---|
| 84 | ECONOM – Stopford, Economia Marítima | 13 / **38%** | a ingerir (PDF "ocr") |
| 66 | L9432 – Transporte aquaviário | 2 / 30% | a ingerir |
| 80 | IMO-Fadiga – MSC.1/Circ.1598 | 3 / 33% | a ingerir |
| 35 | IMO-Radar – MSC.192(79) | 5 / ~60% | a ingerir |
| 67 | NCA_MET – Miguens v. III, cap. 45 | 5 / 40% | a ingerir (128 MB, verificar se é escaneado) |
| 24 | PIANC-DMI – Ship Dimensions | 5 / 40% | **PDF ausente na pasta 2027**; usar o de `Pilot 2024\...\24 - PIANC - DMI` |
| 39 / 38 | IMO-DP2 / DP1 – MSC.1580 / MSC.738 | 2+2 / 50–100% | a ingerir |
| 28 | IMO-SOLAS cap. V | 2 / 50% | a ingerir |
| 09 / 70 | MESQUITA-Ondas | 4 / 50% | a ingerir (6 PDFs) |
| 04 | PSH – Bertram | 18 / 56% | ✅ ingerido |
| 81 | SBG-Emotion – Livingstone | 7 / 57% | a ingerir (**191 MB**, provável OCR) |
| 71 | MET-PIANC – Hydro/Meteo | 10 / 60% | a ingerir |
| 68 | METNOÇ – Ynoue et al. | 5 / 60% | a ingerir (3 PDFs, versão "ocr") |
| 57 | L12815 – Lei dos Portos | 8 / 62% | a ingerir |
| 22 | MAS – Clark, Mooring and Anchoring | 8 / 62% | a ingerir (105 MB) |
| 19/30 | TPPM – Nayak | 27 / 64% | ✅ ingerido |
| 32 / 72 / 65 | N511 / N701 / L7652 | 3 cada / 67% | a ingerir |
| 77 | Planejamento Portuário – CONAPRA | 12 / 68% | a ingerir |
| 08 | MESQUITA-Manobrabilidade | 27 / 72% | a ingerir (47 PDFs, um por capítulo) |
| 59 / 85 | IMO960 / DPM – Pimenta | 20 / 75%, 16 / 75% | a ingerir |
| 29 | NI – Bento, Navegação Integrada | 27 / 78% | a ingerir |
| 27 / 06 | BPG / MSC1053 | 11 / 82%, 6 / 83% | a ingerir |
| 03 | SRF – Larsson & Raven | 16 / 85% | a ingerir |
| 63, 83, 56, 41 | D2256, MARPOL (D2508), SAR, N501 | 1 cada / 0% | a ingerir |
| 21, 07, 11, 60, 64, 78, 51 | ER, MSC137, IMO-PDMI, Glossário FA, L7642, PIANC-Channel, L14813 | poucas / 100% | a ingerir |

**Para você confirmar:** algumas referências entraram na bibliografia de abril/2026 mas ainda não têm questões na planilha, então não têm a marcação: **61 PND, 62 Decreto 12.481 (Política Marítima), 82 DUDH, 79 NORMAM-224** (esta tem 3 tópicos de giro como "nova"). Sugiro incluir.

**Correções do piloto, feitas antes de ingerir:**
1. **Página impressa:** extrair do cabeçalho ou rodapé da página, e não do rótulo do PDF.
2. **Duas colunas e figuras:** extração por blocos em ordem de leitura (`pymupdf4llm`, já instalado). Fica Docling como alternativa se algum livro continuar ruim.
3. **OCR completo dos escaneados**, rodando em segundo plano.
4. **Relatório de qualidade por fonte:** páginas vazias, % de OCR, amostra de 3 páginas para você conferir.

**Disco:** restam ~4,6 GB no C:. O texto e o índice das matérias novas devem ocupar menos de 1 GB.

## F2 – Base de tradução EN↔PT ✅ (04/12/2026)

**Resultado:**
- `traducao/glossario.csv` com 1.058 pares:
  - 970 do glossário náutico (pasta 55)
  - 82 termos que a banca escreve entre parênteses nos 65 Gabaritos Comentados, revisados um a um
  - 6 termos do piloto
- `traducao/pares_frases.csv` com 3.662 frases TPPM↔TPPM-PT.
- A busca ganhou:
  - expansão pelo glossário
  - resultados alternados entre fontes em inglês e em português
  - a opção `--glossario`

**O que se aprendeu:**
- Os gabaritos não trazem o trecho em inglês ao lado da tradução frase a frase. O alinhamento automático de frases neles não funcionou (só 9 pares, todos ruins).
- SMCP é um glossário só em inglês. O CIS em português é escaneado. Ficaram para depois.
- **O ganho maior foi traduzir a pergunta para o inglês antes de buscar:** 4 de 4 páginas certas entre os 3 primeiros resultados, contra 2 de 4 com a busca em português. Isso virou regra no `CLAUDE.md`.

**Pendente:** você confirmar os termos (status "confirmado") quando quiser. O glossário cresce à medida que a F3 e a F4 encontrarem termos novos (`traducao/termos_manuais.csv`).

### Plano original

**Objetivo:** (a) buscar nos livros em inglês a partir de perguntas em português; (b) gerar questões em português fiéis ao termo técnico do livro; (c) explicar trechos em inglês com a terminologia usada pela banca.

**Como montar (sem serviço externo; a tradução é feita por mim, guiada pelo glossário):**

| Fonte do par EN↔PT | O que extrai |
|---|---|
| **84 Gabaritos Comentados** (`Simulados Práticos`) | É a melhor fonte: cada comentário cita a obra em inglês e traduz o trecho como a banca traduz. Ex.: *tolerable set* → "desvio tolerável"; *hollow-faced* → "face côncava"; *equal lay* → "cocha paralela"; *push-pull* → "empurra-puxa" |
| `English-Portuguese-Glossary-Nautical-Terms.pdf` (pasta 55) | Glossário náutico pronto |
| CIS inglês × português (pasta 75), SMCP | Termos e frases-padrão |
| TPPM × TPPM-PT (mesmo livro nas duas línguas, já na base) | Alinhamento página a página. Cuidado: a tradução tem erros ("Mouro Báltico", "curso" por "rumo"). O glossário prevalece sobre ela |
| MD35 – Glossário das Forças Armadas, Arte Naval | Termos em português "oficiais" |

**Saída:** `traducao\glossario.csv` com as colunas `termo_en | termo_pt (forma usada pela banca) | variantes | área | fonte do par | exemplo | status` (status: extraído / confirmado por você).

**Uso:** a busca passa a expandir a consulta (PT → termos EN do glossário) antes de pesquisar. O gerador de questões consulta o glossário ao traduzir trechos.

## F3 – Teste da base (antes de gerar qualquer questão) ✅ (04/12/2026)

**Resultado** (detalhes em `RELATORIO_F3.md`):
- Busca automática: página certa entre os 8 primeiros em 86% dos casos.
- Agentes independentes: 36/36 acertos, 91% de página coincidente e nenhuma resposta sem fonte.
- **A meta foi atingida e a F4 está liberada.**

Ressalva: as matérias novas quase não têm questões nos gabaritos. As questões geradas na F4 passarão pelo mesmo verificador.

### Plano original

- **Conjunto de teste automático:** de cada gabarito comentado, extraio as questões das matérias novas com o **gabarito oficial e a página de referência**. Só os 84 gabaritos já trazem centenas de questões.
- **Medidas:** % de acerto, % de citação correta (mesma seção ou página do gabarito), % de abstenção e, sobretudo, **0 afirmações sem fonte**.
- **Meta para liberar a F4:** ≥ 90% de acerto nas respondidas, ≥ 80% de página coincidente e nenhuma "alucinação" encontrada na conferência por amostra.

## F4 – Gerador de questões com gabarito ✅ (04/12/2026)

**Resultado do piloto (`questoes/simulados_gerados/001`):**
- 10 questões de TUG, MAS, A960 e MSC1598.
- Tipos: 4 corretas, 2 INCORRETA, 2 afirmativas I–V, 1 V/F.
- Letras: 2 de cada.
- **10/10 aprovadas:** dois verificadores independentes, sem ver o gabarito, chegaram à mesma resposta, com uma única alternativa defensável e nenhum problema.

**Pipeline (cada passo é um script ou um agente):**
1. `scripts/selecionar_trechos.py --n N --materias … [--fontes …] --saida questoes/simulados_gerados/NNN`
   - Escolhe páginas boas, espalhadas pelo livro, ainda não usadas. Gera `pacote.md` com 50% de folga.
2. **Agente gerador:** lê `questoes/estilo_da_banca.md` + `pacote.md` e grava `questoes.json`.
3. `scripts/validar_questoes.py …/questoes.json`
   - Confere o contrato, os trechos na página citada, as letras e as páginas repetidas.
   - O gerador corrige até dar "Sem erros."
4. `scripts/verificacao.py exportar …` gera `verificar_N.md` (sem gabarito).
5. **Agentes verificadores** resolvem pela base e gravam `verificacao_N.jsonl`.
6. `scripts/verificacao.py registrar …` aprova ou reprova cada questão. As aprovadas vão para `questoes/geradas.jsonl`.
7. `scripts/exportar_md.py …` gera a prévia em Markdown. Na F5, o PDF.

**Questão reprovada** volta ao gerador com as divergências; se não tiver conserto, é descartada. O simulado sai com menos questões, nunca com uma fraca.

**Glossário:** os termos novos criados pelo gerador entram em `traducao/termos_manuais.csv` como "sugerido (gerador)", para você confirmar.

### Plano original

**Guia de estilo** (`questoes\estilo_da_banca.md`), extraído dos 135 cadernos e 84 gabaritos:
- Tipos: "assinale a correta", "assinale a INCORRETA", "NÃO corresponde", afirmativas I–V com combinações, sequência V/F, cálculo (rumos, marés, squat).
- Enunciado com cenário: "o Prático X, no navio Y, de arqueação bruta N…" + "De acordo com o livro '…' (AUTOR – ed.: ano)".
- Distratores: **um detalhe trocado** em relação ao livro (número, inversão, sujeito trocado, "mais"/"menos", "sempre"/"nunca"), como visto no piloto.
- Formato do gabarito comentado: `Gabarito` → `Comentário/Referência` (ABNT, cap., seção, página) → `Comentário` (por que cada alternativa está certa ou errada) → `Associação ao conteúdo programático do PSCPP: item N` → trecho-fonte.

**Pipeline por questão:**
1. Escolher o item do Anexo 2-A e a matéria. Prioridade: matérias novas com menos questões ou menor acerto seu.
2. Buscar os trechos na base.
3. Redigir a questão e o comentário.
4. **Verificador independente:** outra sessão resolve sem ver o gabarito e confere cada alternativa contra o trecho.
5. Só aprova se o verificador chegar ao mesmo gabarito **e** toda alternativa tiver fonte.
6. Gravar em `questoes\geradas.jsonl`.

**Contrato de dados (JSON):** `id, materia, item_anexo_2A, tipo, enunciado, alternativas[a–e], gabarito, comentario, referencia_abnt, paginas, trechos_fonte[], verificacao{status, divergencias}, criado_em`.

## F5 – Serviço de geração HTML → PDF ✅ (04/12/2026)

**Resultado:**
- `gerador_pdf/render.py` gera o caderno e o gabarito comentado do simulado 001: 5 e 13 páginas, cerca de 0,3 MB cada.
- O motor é o Edge via Playwright. O cabeçalho, o texto lateral e o rodapé são carimbados com PyMuPDF, porque o Chromium não imprime bem elementos fixos nas margens.
- Detalhes em `gerador_pdf/README.md`.

### Plano original

**Estrutura reproduzida dos Simulados Práticos** (analisada no caderno e no gabarito nº 223):
- A4 retrato, margens estreitas.
- Capa: título "Caderno de Questões nº N" centralizado em vermelho, faixas decorativas no topo e no rodapé.
- Páginas internas: logotipo centralizado no topo; **texto vertical na margem esquerda** ("CADERNO DE QUESTÕES Nº N"); "**QUESTÃO N**" em negrito; alternativas "(a)…(e)" em parágrafos; rodapé "– N de M –".
- Corpo em fonte condensada leve (Arial Nova Cond Light; Calibri nos títulos).
- Gabarito comentado: mesma página + blocos **Gabarito / Comentário-Referência / Comentário (itálico) / Associação ao conteúdo programático**, com recorte do trecho-fonte destacado.

**Tecnologia:**
- Modelos HTML/CSS (Jinja2) com CSS de página A4.
- PDF gerado pelo **Microsoft Edge já instalado**, controlado via Playwright (`channel="msedge"`), sem baixar outro navegador. Isso permite cabeçalho e rodapé com "– N de M –".
- Comando único: `gerar_simulado.py --materias ... --n 70` → `Simulado_IA_NNN_caderno.pdf` + `Simulado_IA_NNN_gabarito.pdf`.
- Fontes: Calibri está instalada. **Arial Nova** e **Franklin Gothic Heavy** não estão: Arial Nova é gratuita como fonte opcional do Windows (Configurações → Fontes). Sem ela, uso Arial Narrow, que é muito parecida.

⚠️ **Marca:** reproduzo a **estrutura e a aparência** (diagramação, fontes, numeração, blocos do gabarito), mas **não o logotipo nem o nome "Simulados Práticos"**, que pertencem a outra empresa. Também não reproduzo a marca d'água com o seu CPF. O cabeçalho será neutro (ex.: "Simulado IA – Base PSCPP"), e cada PDF trará a indicação de que foi gerado por IA a partir da bibliografia oficial, para nunca ser confundido com o material do curso.

## F6 – Skill "simulado" ✅ (04/12/2026)
**Como usar:** em qualquer sessão do Claude Code, peça em linguagem natural, por exemplo "crie um simulado de 12 questões de Meteorologia e PPORT". A skill pessoal `C:\Users\marce\.claude\skills\simulado\SKILL.md` conduz todo o processo.

Etapas:
1. `scripts\simulado.py novo --n N --materias … [--fontes …]` seleciona as páginas e divide em lotes de até 10 questões (`pacote_K.md`). Avisa quando uma matéria não tem fonte na base.
2. Um agente gerador por lote, em paralelo, usando o prompt `questoes\prompts\gerador.md`. A mistura de tipos de questão segue a banca.
3. `simulado.py juntar NNN` junta os lotes, embaralha, equilibra as letras do gabarito e valida.
4. `verificacao.py exportar <pasta> --lotes ceil(N/5)` e um verificador cego por lote (`questoes\prompts\verificador.md`), seguidos de `verificacao.py registrar`.
5. Uma rodada de reparo, se necessário: `exportar --pendentes`. O que continuar reprovado fica fora do PDF.
6. `simulado.py finalizar NNN` gera os PDFs e os copia para `Pilot 2027\Simulados\Simulados IA`.

`simulado.py status NNN` mostra o andamento e `simulado.py materias` lista o que existe na base.

**Teste de ponta a ponta (simulado 002):**
- 12 questões em português de Meteorologia, PPORT e N224, das fontes ONDAS, METNOC, MET-PIANC, N701 e PPORT.
- "Navio-fantasma" foi corretamente apontado como ausente da base.
- 2 geradores e 3 verificadores, com cerca de 4 minutos de geração e 1 de verificação: **12/12 aprovadas**.
- Saída: caderno de 6 págs. e gabarito de 15 págs.

**Correção encontrada no teste:** em DPM, MN21, ONDAS, PSH1 e SRF a página impressa não tem deslocamento constante, porque há páginas de figura ou em branco inseridas.
- `scripts\corrigir_impressa.py` recalcula o deslocamento por trechos, a partir do número do rodapé confirmado por páginas vizinhas, e corrigiu 1.074 rótulos.
- As cinco fontes foram reindexadas.
- Limitação: as páginas de índice do SRF, que não têm número, herdam o último deslocamento.

**Pendente (próximas versões):**
- `distribuicao` por peso do Anexo 2-A.
- `foco=erros`, a partir da planilha.
- Lançar o resultado do simulado na planilha.

## F7 – Expansão para o conteúdo completo ✅ (04/12/2026)
**Resultado:** entraram 43 fontes de uma vez, num único lote. A base passou de 49 para 92 fontes, com 15.465 páginas e 55.093 trechos. Índice e textos ocupam cerca de 530 MB.
- **OCR:** PNA3, REB, NSH e COLREG, com cerca de 2,5 h só para o OCR (o PNA vol. III levou 2 h).
- **Arte Naval:** os oito capítulos foram juntados em `pdf_extra\AN.pdf`.
- A lista de fontes e o mapa NORMAM antiga → nova estão no `CLAUDE.md`.

**Página impressa:**
- `corrigir_impressa.py` aplicado em METOC, CIS e REB.
- ROTEIRO ficou sem rótulo de página, porque os números do rodapé não são páginas.
- As páginas "vazias" das NORMAMs são folhas em branco (só ~27 caracteres).

**Teste de busca** (`teste_busca.py --fontes …`, contra 1.676 questões dos gabaritos que citam obras da F7):
- Obra entre os 8 primeiros resultados: **88%**.
- Página citada (±1) entre os 8 primeiros, onde a edição é comparável: **84%** (464/555). Na F3 foi 86%.
- METOC 86% e NCA1 96% de página; NSH 91% de página filtrada.
- Pontos fracos:
  - CIS (53% de obra): pergunta em português, livro em inglês. Traduza a pergunta antes de buscar.
  - NSH (43% de obra na busca aberta): o tema se confunde com PNA e TUG. Filtre pela obra.
  - Escada de prático (A1045 38%): há cinco documentos parecidos.
  - PNA3 (70%): veio de OCR.
  - Carta 12000 e cartas de correntes: são símbolos e figuras.
- `teste_extrair.py` agora mapeia as referências da F7, incluindo NORMAMs antigas, RIPEAM, SHFM/NSH e Lei do TM. Restam 143 referências sem obra, quase todas de "Squat, Interaction and Manoeuvring" e "Utilização de Rebocadores nos Portos", que não estão nas pastas.

**Pendente:**
- Teste com agentes (como na F3) para as obras da F7.
- Páginas avulsas de errata de MN21 e ONDAS.
- CIS em português (OCR de 175 págs.), se fizer falta.

---

## Ordem de execução e esforço

| Fase | Entrega | Sessões de trabalho* |
|---|---|---|
| F1 | ~40 referências das matérias novas ingeridas + relatório de qualidade | 1–2 (+ OCR em segundo plano) |
| F2 | `glossario.csv` com os pares mais frequentes + busca com expansão PT→EN | 1 |
| F3 | Conjunto de teste das matérias novas + relatório de acerto e citação | 1 |
| F4 | Guia de estilo + gerador com verificação + primeiras 20 questões para você avaliar | 1–2 |
| F5 | Modelos de caderno e gabarito + PDF de um simulado de 10 questões | 1 |
| F6 | Skill "simulado" com os parâmetros acima + lançamento do resultado na planilha | 1 |
| F7 | Matérias antigas, em lotes | 1 por lote |

\* Sessões de trabalho comigo. Os tempos de OCR e de processamento rodam sozinhos.
