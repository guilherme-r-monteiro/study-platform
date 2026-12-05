# Base PSCPP – instruções para qualquer sessão do Claude

> Em outro computador: leia primeiro `README.md` (o que está fora do git, como rodar, estado e próximos passos).

Base de conhecimento local para o Processo Seletivo à Categoria de Praticante de Prático (PSCPP 2027).
Usuário: candidato que estuda por resumos em slides, gravações em áudio e simulados (ver `..\Pilot 2027\20260728-Gestão de Exercícios Simulados e Provas.xlsx`).

## Regras de resposta (obrigatórias)
1. **Só afirme conteúdo técnico que você encontrou na base.** Cite sempre `[CÓDIGO, PDF p.N]` e, quando ajudar, um trecho literal curto.
2. Se a busca não encontrar, diga **"não encontrei na base"**. Pode oferecer conhecimento geral, mas **marcado como tal**, nunca misturado com o que veio da bibliografia.
3. Ao cruzar obras, mostre cada autor separadamente e aponte divergências.
4. Questões de prova copiam o livro e trocam um detalhe. Confira o detalhe de **cada alternativa** contra o trecho.
5. Nunca reproduza capítulos inteiros. As obras têm direitos autorais e esta base é de uso pessoal e local.

## Como buscar
Execute a partir desta pasta (PowerShell):
```powershell
$env:PYTHONIOENCODING="utf-8"; $env:HF_HUB_DISABLE_SYMLINKS_WARNING="1"
.\.venv\Scripts\python.exe scripts\search.py "termo ou pergunta" -k 8 --fonte TUG     # busca híbrida
.\.venv\Scripts\python.exe scripts\search.py --pagina TUG 120                        # página inteira
.\.venv\Scripts\python.exe scripts\search.py --glossario "rebocador"                # glossário EN<->PT
```

**Pergunta em português sobre um livro em inglês (regra testada na F2):**
1. Traduza a pergunta para o inglês, usando os termos do livro e consultando o glossário com `--glossario`.
2. Faça duas buscas: uma em inglês e uma em português. A busca também expande sozinha os termos do glossário.

No teste, a busca só em português não trouxe as páginas certas de TUG em 2 de 4 casos. A busca com a pergunta traduzida acertou as 4 entre os 3 primeiros resultados.

- Os resultados alternam fontes em inglês e em português, conforme o campo `idioma` do `catalogo.json`.
- O glossário (`traducao\glossario.csv`) prevalece sobre a tradução TPPM-PT, que tem erros.
- Status dos termos:
  - "revisado (IA)" e "PILOTO": forma usada pela banca.
  - "extraído": vem do glossário náutico genérico.
  - "confirmado": termo que o usuário confirmou.
- Ao gerar questões em português a partir de um livro em inglês, use o termo do glossário e, na dúvida, o termo em inglês entre parênteses, como a banca faz.
- A busca combina palavra exata (BM25/FTS5) e significado (modelo multilíngue local), com fusão por ranking.
- Os livros estão em inglês: busque com os termos do livro. Use também `Grep` direto em `fontes\*.md`, que têm marcadores `<!-- p.N impressa=X -->`.
- **PDF p.N** é a página do arquivo PDF. O campo "impressa=" é a página impressa, detectada no cabeçalho ou rodapé: número simples (deslocamento constante) ou capítulo-página ("39-42", em NCA3, NI, N511 e N224). Fontes sem "impressa=" (TPPM, MD35, PND, METNOC, N501, leis curtas) devem ser citadas só pela página do PDF. Em caso de dúvida, confira o número no texto da página.
- **Miguens:** a NCA3 é o **vol. III**, com os capítulos 34 a 47 (rótulos "capítulo-página", ex.: "42-19"). Os gabaritos citam a paginação contínua do livro (ex.: "Cap. 42, pág. 1644"), então busque pelo capítulo. O vol. I (caps. 1–15) está na base como NCA1, também com rótulos "capítulo-página". O vol. II (caps. 16–33) não está.
- **Fórmulas:** a extração do PNA2 (e de outras fontes em duas colunas) perde símbolos matemáticos (σ, p₀…). Quando a fórmula importa, confira a página no PDF.
- **Abstenção:** antes de dizer "não encontrei na base", confira o catálogo. O assunto pode estar em outra obra da base; MN21, por exemplo, reproduz trechos do PNA vol. III. Nesse caso, responda citando a obra em que encontrou e avise que não é a obra citada no enunciado.
- **Edições:** a base tem TUG 4ª ed. e Miguens vol. III revisado. Questões que citam edições anteriores costumam ter o mesmo texto, mas trechos podem faltar.
- **Desempenho medido na F3** (`RELATORIO_F3.md`): 36/36 acertos numa amostra de 48 questões de gabaritos, 91% de página coincidente e nenhuma resposta sem trecho verificável.
- MAS veio de OCR e teve as palavras coladas separadas automaticamente. Pode haver pequenos erros de grafia, então prefira a busca híbrida a um Grep literal.
- A busca por palavra exata (Grep com o termo literal do livro) foi a mais eficaz no piloto. Comece por ela e use a busca híbrida para temas descritos com outras palavras.

## Fontes indexadas (F1 + F7 – toda a bibliografia do Anexo 2-B, 04/12/2026)
São 92 fontes, 15.465 páginas e 55.093 trechos. A lista completa, com a referência de cada uma, está em `catalogo.json`; as da F7 têm `"lote": "F7"`. A qualidade por fonte está em `RELATORIO_INGESTAO.md`.

**F7 (bibliografia antiga e restante):**
- **Manobra:** PNA3 (PNA vol. III, OCR), NSH (Crenshaw cap. 2, OCR), MSC1228 (tempo adverso)
- **Arte naval:** AN (Arte Naval, caps. 1, 2, 3, 8–12 – PDFs de 2005 juntados em `pdf_extra\AN.pdf`), SFTM (MacElrevey 5ª ed.), REB (Rebocadores Portuários, OCR), escada de prático: SOLASV23, MSC1495, MSC1428, A1045, A1108
- **Navegação:** NCA1 (Miguens vol. I, caps. 1–15), BTM, N202, N601, N602, A1106 (AIS), MSC530 (ECDIS), COLREG (RIPEAM, OCR parcial) e COLREG-GUIA (Cockcroft – complementar, não consta do Anexo 2-B)
- **Legislação:** N201, N204, N302, N311, N112, L2180, LESTA, RLESTA, P37 (HTML), LC97
- **Publicações náuticas:** C12000, AVNAV, ROTEIRO (sem página impressa: cite a do PDF), LAR, FAROIS, CPILOTO, CORRMARE (só cartas), CATCARTAS
- **Meteorologia:** METOC (Lobo & Soares, "Meteorologia e Oceanografia – Usuário Navegante", 4ª ed.)
- **Comunicações (VI):** SMCP, EROG (Radioperador Geral), CIS (Código Internacional de Sinais, em inglês)
- **Conhecimentos gerais:** FAL14

**NORMAMs antigas → novas** (os gabaritos antigos citam a numeração antiga): 01→N201, 02→N202, 08→N204, 09→N302, 12→N311, 17→N601, 22→N112 (Cerimonial), 26→N602. O texto foi reorganizado na mudança: procure pelo assunto, não pelo número do item.

**Fora da base:**
- Não estão nas pastas da bibliografia: "Squat, Interaction and Manoeuvring" (Nautical Institute) e "Utilização de Rebocadores nos Portos", ainda citados nos gabaritos antigos.
- Deixados de fora de propósito: Almanaque Náutico e Tábuas das Marés (tabelas), CIS em português (escaneado; o inglês está na base), NPCP-RJ. PSH2 é o mesmo arquivo do PSH1.
- Arte Naval: a base tem os capítulos de 2005, mas os gabaritos citam a 8ª ed. (2019), com paginação contínua (ex.: "cap. 9, pág. 682"). Procure pelo capítulo e pelo assunto.

**F1 (matérias novas):**

- **Navegação e manobra:**
  - SRF, MSC1053, MSC137, MN21 (Mesquita, Manobrabilidade), ONDAS (Mesquita, Ondas), IMO-PDMI, PIANC-DMI
  - PSH1, PNA2 e TUG (matérias antigas, mantidas do piloto)
- **Estabilidade, amarração e equipamentos:** ER, MAS, BPG, SOLAS
- **Navegação e radar:** NI, NCA3 (Navegação vol. III), MSC192, N511, N501, N701, N224
- **DP e fadiga:** MSC738, DP-COP, MSC1580, MSC1598, SBG (Emoções)
- **Meteorologia e oceanografia:** METNOC, MET-PIANC
- **Portos e canais:** PPORT, PIANC-CH, L12815
- **Pilotagem:** TPPM e TPPM-PT (original e tradução)
- **Legislação e políticas:**
  - leis e decretos: L14813, L7642, L7652, L9432, D2256, D12481, PND
  - SAR, A960, DUDH, MD35 (Glossário das Forças Armadas)
- **MARPOL:** D2508, MARPOL-VI, MEPC201
- **Economia e direito marítimo:** ECONOM, DPM

Os arquivos avulsos "LIVRO 1 … pag N" (47) e "LIVRO 2 … pag N nova" (5), que parecem errata ou páginas atualizadas de MN21 e ONDAS, ainda não foram ingeridos.

**Manutenção:**
- Adicionar uma fonte: inclua-a em `catalogo.json` e rode `scripts\ingest.py --only CODIGO`. A extração usa duas colunas e OCR automaticamente.
- Refazer uma fonte: `--force`.
- Reindexar a partir do `.md` sem refazer OCR: `scripts\reindex_md.py CODIGO [--separar-palavras]`.
- Remover uma fonte: `scripts\remove_fonte.py CODIGO`.
- Gerar o relatório de qualidade: `scripts\relatorio.py`.

## Gerar questões (F4)
Siga o pipeline da F4 em `ROTEIRO.md` e as regras de `questoes/estilo_da_banca.md`.
- O gerador nunca abre `questoes/gabaritos` nem `questoes/teste`: as questões devem ser novas.
- O verificador nunca abre `questoes.json`, `geradas.jsonl` nem `pacote.md`.
- Gere sempre a partir do original (TPPM), não da tradução TPPM-PT.
- PDF: `.\.venv\Scripts\python.exe gerador_pdf\render.py questoes\simulados_gerados\NNN`. Só entram as questões aprovadas.

## Simulado completo (F6)
- **Fluxo:** pedido em linguagem natural → skill `simulado` (`~\.claude\skills\simulado\SKILL.md`), que usa `scripts\simulado.py` (`materias`, `novo`, `juntar`, `status`, `finalizar`) e os prompts `questoes\prompts\gerador.md` e `verificador.md`.
- **Saída padrão:** `..\Pilot 2027\Simulados\Simulados IA`.
- **Trecho de uma obra** (capítulo, item, seções): `simulado.py novo --n 10 --fontes COD` com `--secao 2.26`, `--secao 2.4 2.5`, `--secao "Capítulo 42"`, `--de "título" --ate "título seguinte"` ou `--paginas 58-67`. Confira a faixa impressa contra o sumário.
- **Página impressa com deslocamento variável** (páginas inseridas): rode `scripts\corrigir_impressa.py [COD] [--aplicar]` e depois `reindex_md.py COD`. Já aplicado em DPM, MN21, ONDAS, PSH1 e SRF.

## Desempenho do candidato e painel (F8)
- **Atualizar:** `.venv\Scripts\python.exe scripts\desempenho.py tudo`. O comando:
  1. lê a aba "Base Simulados" da planilha, só para leitura, com acerto ou erro de cada questão dos Simulados Práticos 95 a 223;
  2. lê os gabaritos comentados, extraídos de novo com `scripts\extrair_gabaritos.py` quando chegam simulados novos;
  3. liga cada questão à obra, ao capítulo e a um item do Anexo 2-A;
  4. recalcula o domínio.
- **Base de dados:** `desempenho\desempenho.sqlite`, local e fora do git porque contém texto das questões do curso. Tabelas `questao`, `resposta`, `edital` e `dominio`.
- **Classificação no Anexo 2-A:**
  - `desempenho\obra_edital.json` diz quais itens cada obra cobre.
  - Questões já classificadas por agentes de IA ficam em `desempenho\classificar\resultado_*.jsonl`; são 7.910, cerca de 980 com confiança baixa.
  - As demais são classificadas por semelhança de texto (fastembed, palavras do título e voto do capítulo).
  - Para questões novas: `exportar-classificacao --lotes N`, depois agentes, depois `tudo`.
- **Domínio** (`scripts\dominio.py`):
  - média de acertos com meia-vida de 40 simulados, encolhida para o nível acima (K=4), com faixa de 80%;
  - prioridade = peso do tópico nos simulados × (1 − domínio) × 100, ou seja, pontos perdidos a cada 100 questões.
- **Painel:**
  - abrir com `abrir_painel.bat` ou `.venv\Scripts\python.exe painel\servidor.py`, em http://127.0.0.1:8765;
  - rotas `/api/painel`, `/api/questoes` e `/api/questao`;
  - a próxima fase (responder questões no navegador e gravar em `resposta` com `origem='web'`) entra como novas rotas no mesmo servidor.
- **Respostas grandes em localhost** às vezes são cortadas nesta máquina (cerca de 19 s e conexão reiniciada). Por isso o servidor compacta com gzip e o navegador tenta de novo.
- **Assuntos cobrados nos simulados sem item próprio no Anexo 2-A**, segundo os agentes: Miguens vol. III cap. 40 (navegação fluvial), direito do mar (METOC cap. 11), mastreação e aparelhos de carga (Arte Naval), squat e interação navio-navio, e sinais de duas letras do CIS. Ficaram no item mais próximo, com confiança baixa.

## Pastas
- `fontes\` – texto convertido, uma fonte por arquivo `.md`
- `indice\base.sqlite` – trechos, índice de palavras e vetores; `indice\modelos\` – modelo de embeddings
- `questoes\gabaritos\` – texto dos 65 Gabaritos Comentados (sem CPF; uso local, fora do git), referência de estilo da banca
- `traducao\`:
  - `glossario.csv`: 1.058 pares EN↔PT (glossário náutico, termos da banca, piloto)
  - `revisao_gc.csv` e `termos_manuais.csv`: revisões à mão; rode `scripts\glossario.py` para regenerar o glossário
  - `pares_frases.csv`: 3.662 frases TPPM↔TPPM-PT alinhadas; uso local
- `piloto\` – teste do simulado 223
- `scripts\` – ingestão, busca, glossário (`glossario.py`), alinhamento (`alinhar_frases.py`), gabaritos (`extrair_gabaritos.py`)
- Python 3.12 em `.venv`. O Python usa `truststore` porque a rede inspeciona HTTPS.

## Plataforma de estudo (`pscpp\`)
- Abrir: `plataforma.bat` (http://127.0.0.1:8765). Banco: `desempenho\desempenho.sqlite`; `PSCPP_DB` aponta para outro banco (testes). Arquitetura em `docs\plataforma\ARQUITETURA.md`; testes: `.venv\Scripts\python.exe -m pytest`.
- Telas: Giros (lista; a linha expande com cronômetro, PDF, Praticar, recall e Concluir giro), Planejamento (fila de vencidos projetada em 60 dias, simulação de giros/dia, lista completa de cada um dos 14 dias), Simulados (resolver no navegador), Desempenho (drill-down por Bibliografia — obras da mais cobrada para a menos — ou por Edital; só questões do curso e SÓ respostas de simulados: questões feitas no estudo contam apenas para o giro), Acervo.
- Concluir giro exige ACTIVE RECALL (20–100%) e avaliação (difícil/bom/fácil), gravados em `giro_evento`. O recall manda no próximo intervalo: fator = 0,7 × fator_recall × avaliação + 0,3 × fator_acerto (`pscpp/agenda.py`, parâmetros em `config.PADRAO`). Giros da planilha, sem recall, usam só o acerto.
- Praticar: lotes de 10 (`questoes.selecionar_pratica`): erradas pesam 5, novas 3, certas 1–3; mistura curso e IA (mín. 3 de cada); um card por vez, resposta gravada ao confirmar.
- Agenda: `pscpp\agenda.py` (regras no cabeçalho, só números do banco). Giros da planilha + `giro_evento` da plataforma.
- Dificuldade da turma: `scripts\dificuldade.py` gera `desempenho\curso\dificuldade.json` (local); `python -m pscpp.dificuldade importar` grava `dificuldade_questao/_topico/_meta` (migração 004). `recalcular` faz as duas coisas (θ e δ com as respostas novas). Na agenda: intervalo × exp(0,5·δ) em [0,6; 1,4]; prioridade separa difícil para todos de lacuna (motivo no Planejamento); tópicos "Matéria Nova" com peso × 1,5 (`peso_materia_nova`); na prática, erro inesperado pesa mais. Questão e linha do giro mostram turma % e previsto %.
- Questões: origem `SP` (curso) e `IA` (Claude) sempre separadas. Respostas web: `resposta.origem='web'`; em branco não são gravadas.
- Contestar: `questao_invalida` (fora de todo cálculo de acerto) + `questao_feedback` (fila). A skill `simulado` trata a fila antes de gerar: `python -m pscpp.feedback pendentes|processar ID --acao ...`; lições em `questoes\prompts\licoes.md`.
- Questões IA aprovadas entram no banco com `scripts\desempenho.py registrar-ia NNN` (também dentro de `tudo`).
- Gravações: `python -m pscpp.audio varrer|transcrever` (faster-whisper small, CPU; ~4× tempo real). 7.929 arquivos, mas só ~1.493 gravações únicas (~516 h): as pastas datadas são cópias. Transcrição é feita pelo algoritmo, nunca pelo Claude. `av==16.0.1` fixo.
- Celular: o servidor escuta só em 127.0.0.1; o acesso de fora é pelo Tailscale (`tailscale serve --bg 8765`, só os aparelhos da rede do usuário, HTTPS; endereço https://pscpp.tail0d4ed5.ts.net ou o curto http://pscpp (`tailscale serve --bg --http=80 8765`; MagicDNS), máquina renomeada com `tailscale set --hostname=pscpp`; desligar: `tailscale serve --https=443 off`). Não abrir a porta na rede local: a plataforma não tem senha.
- Gravações ligadas ao giro: nº do tópico no nome ("532 - Arte Naval - Cap 8"); mapas mentais "MM NNN" pela aba Matérias da planilha (slide → matéria → obra); revisões "Rev N <obra>" pela obra no nome (`gravacao.obra/vinculo/slide`, migração 005). Na linha do giro aberta, a lista de gravações toca no tocador fixo do rodapé (velocidade, ±15 s, posição guardada por gravação, controles na tela de bloqueio); a transcrição fica escondida até pedir (T). O servidor transcreve sozinho em segundo plano (`pscpp/transcritor.py`: lotes de 15 min, prioridade baixa, ~1/3 dos núcleos, fila pelos tópicos da agenda); pausa/retoma no Acervo; `PSCPP_TRANSCREVER=0` desliga.
- Limitação: questões do curso extraídas de PDF não têm figuras nem fórmulas.

## Gravações estruturadas e cards (`docs\plataforma\ROADMAP_cards.md`)
- `python -m pscpp.trechos atualizar`: R1 + R2 para as transcrições novas (o transcritor chama ao abrir e depois de cada lote, em prioridade baixa). R3 e R4 só sob demanda: `--etapas fontes,questoes,cards` (pesado: evite rodar junto com a transcrição). `python -m pscpp.trechos buscar "termo"` ou `scripts\search.py "termo" --gravacoes`: trechos de gravação com o tempo.
- R1: janelas ≥45 s (passo 30 s) em `janela`; no índice, `gravacao_trechos` (tipo='gravacao', chave = nome minúsculo|bytes, cópias não duplicam). `PSCPP_INDICE` aponta para outro índice (testes).
- R2 (`pscpp/cobertura.py`): `trecho_fonte` (janela → 5 passagens do livro, cosseno); coberto = cosseno ≥ `limite_coberto`, calibrado pelos pares conferidos (`trecho_fonte_aval`). Capítulo de cada passagem de toda a bibliografia em `livro_trecho`.
- **Acervo › Cobertura** (prioridade do usuário): bibliografia inteira por obra → capítulo → página, ordenada pelo peso na prova (fração das questões SP), % de passagens cobertas, gravações transcritas/total por obra, lacunas mais cobradas sem gravação, % do acervo transcrito (sem os giros 2..N, que não são transcritos). API `/api/cobertura[?obra=[&capitulo=]]`.
- R3 (`pscpp/ligacao.py`, sob demanda): `questao_trecho`, `questao_passagem`, vetores em `questao_vetor`. "▶ ouvir o trecho" nas correções.
- R4/R5 (`pscpp/cards.py`, `pscpp/revisao.py`): cards em massa DESLIGADOS. `python -m pscpp.cards [chave]` gera um card de áudio só (validação do conceito), da gravação de tópico mais bem ligada ao livro. "Revisar" no painel do giro (SP · áudio · IA, notas 1–4, FSRS em `card_estado`/`card_revisao`). Revisão não conta no Desempenho. Sem exportação Anki (o usuário não usa Anki).
- R7: `scripts\acervo_r7.py` gera o plano de consolidação (`docs\plataforma\RELATORIO_R7.md`, `desempenho\r7_plano.csv`). Só relatório: apagar ou zipar exige OK explícito.
- Servidor de teste: launch.json "plataforma-teste" (porta 8766, banco de cópia via `PSCPP_DB`, `PSCPP_TRANSCREVER=0`).
