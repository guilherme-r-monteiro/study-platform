# Roadmap: gravações estruturadas e revisão em cards

> Superseded for the target design by [docs/architecture/](../architecture/README.md). This document describes the existing installation and stays as its record.


Objetivo: todas as gravações transcritas, recortadas em trechos ligados a tópico, livro e questões, e usadas como cards. A revisão de cada tópico alterna questões de simulado (SP), questões de IA e trechos de áudio. Você ouve, tenta responder e marca o quão familiarizado está. A familiaridade alimenta o agendamento do card e o recall do giro.

**Mudança de prioridade (05/12/2026, pedido do usuário):** o principal é a visão de quanto as gravações cobrem a bibliografia (R1 + R2 em todas as transcrições, a cada lote; Acervo › Cobertura por obra → capítulo → página, pelo peso na prova). Cards em massa parados: um único card de áudio para validar o conceito. R6 (Anki) removido: tudo fica na plataforma.

Situação em 05/12/2026:
- 1.493 gravações únicas, ~516 h e 30 GB, espalhadas em 7.929 arquivos (185 GB). As pastas datadas são cópias.
- Disco C: com ~7 GB livres.
- Transcrição automática rodando (faster-whisper small, ~4,4× o tempo real); o histórico completo leva ~120 h de processamento.

## Regras que valem para todas as fases
- A transcrição é feita só pelo algoritmo (faster-whisper), nunca pelo Claude.
- Os arquivos de áudio originais nunca são movidos, apagados nem regravados. Consolidar ou zipar (R7) só acontece com OK explícito do usuário.
- Disco: nada de recortar áudio em massa no C:. Um trecho é uma referência (arquivo, início, fim). Sem recorte físico (o tocador usa início e fim).
- Questões do curso, livros e áudios ficam locais (gitignored). 
- Desempenho continua só com simulados. Cards e prática contam só para o giro e para o agendamento dos cards.
- UI: mínimo de texto, só %, números rastreáveis ao banco, estilo náutico; no celular, primeiro.

## R1 · Transcrições no índice de busca (incremental) — ✅ pronto
> `pscpp/trechos.py` + `pscpp/indice.py`, migração 006. Janelas ≥45 s com passo de 30 s em `janela` (banco da plataforma) e em `gravacao_trechos` + `gravacao_trechos_fts` no `indice/base.sqlite` (tipo='gravacao', chave = nome|bytes, então cópias não duplicam). Vetor = média de pedaços de 60 palavras (o modelo corta em 128 tokens). Estado em `janela_gravacao` (transcrição refeita = janelas refeitas). O transcritor roda `python -m pscpp.trechos atualizar` ao abrir e depois de cada lote. Busca: `python -m pscpp.trechos buscar "termo"` ou `scripts\search.py "termo" --gravacoes`.

- Janelas de ~45 s, com sobreposição, montadas a partir de `transcricao.segmentos` (início e fim em segundos).
- Entram no `indice/base.sqlite` (FTS5 + vetores do mesmo modelo local) com `tipo='gravacao'`, separadas dos livros.
- Um job incremental roda a cada lote transcrito, chamado pelo `pscpp/transcritor.py` depois de cada lote.
- Pronto quando a busca devolve trechos de gravação com tempo e o job não reprocessa o que já foi feito.

## R2 · Gravação × bibliografia — ✅ pronto
> `pscpp/cobertura.py`, migração 007. Top-5 passagens por janela (BM25 com expansão do glossário + cosseno, RRF), restritas à obra da gravação (ou do tópico) → `trecho_fonte` com o cosseno. "Coberto" = cosseno ≥ `limite_coberto` (padrão 0,6; a calibração grava o limite que mais acerta os pares conferidos, com ≥10 pares). Capítulo da passagem em `livro_trecho` (rótulo capítulo-página ou questão mais próxima que cita a página, até 15 p.). Divergências em `divergencia` (mesma unidade, valor diferente). Tela: Acervo › Cobertura — toda a bibliografia (capítulos mapeados para todas as obras do catálogo), obra → capítulo → página pelo peso na prova (fração das questões SP), % coberto, gravações transcritas/total por obra, lacunas mais cobradas sem gravação, % do acervo transcrito (sem giros 2..N), divergências com ▶ no minuto; conferir pares para calibrar. Roda automaticamente (com R1) depois de cada lote.

- Para cada janela, as k passagens do livro mais próximas pela busca híbrida, restritas à obra da gravação quando ela é conhecida.
- Grava `trecho_fonte(janela, obra, pagina, score)`.
- Calibrar o limite de "coberto" numa amostra de ~40 pares que o usuário confere na plataforma (sim/não).
- Saídas:
  - **Cobertura por capítulo:** % das passagens do livro tocadas por alguma gravação.
  - **Lacunas:** passagens muito cobradas sem gravação.
  - **Divergências:** número ou termo diferente entre a janela e o livro, só sinalizadas para conferir.

## R3 · Gravação × questões — ✅ pronto (sob demanda: `trechos atualizar --etapas fontes,questoes`)
> `pscpp/ligacao.py`, migração 008. Texto cobrado = enunciado + alternativa correta; vetores em `questao_vetor` (índice, com hash: só questão nova ou mudada é recalculada). `questao_trecho`: 3 melhores janelas da mesma obra (cosseno ≥ 0,45); "cobre" = ≥ `limite_questao` (0,6). `questao_passagem`: 3 passagens do livro da obra. Tela: "▶ ouvir o trecho · m:ss" na correção (prática, simulado, gaveta, revisão); no painel do giro, "cobrem X% das questões" (gravações do tópico × questões do tópico).

- Para cada questão (SP 9.030, IA 62 e, se vierem, provas anteriores como origem própria), as janelas de gravação e as passagens do livro que a respondem.
- Grava `questao_trecho(questao, janela, score)`.
- Na correção da questão: botão "ouvir o trecho", que leva o tocador ao minuto.
- No giro: % das questões cobradas do tópico que a sua gravação cobre.

## R4 · Trechos de áudio = cards — ⏸ só um card (validação); em massa desligado
> `pscpp/cards.py`, migração 009. Trechos de 30–120 s sem sobreposição, corte onde o cosseno entre janelas vizinhas cai abaixo de média − 0,5·desvio da gravação. Capítulo: o do tópico (gravação com nº) ou o da passagem do livro. Frente: questão (R3) › lacuna (frase do livro com termo comum trocado por ____, se cosseno ≥ limite_coberto) › "Explique: <tópico>". `card` com ref = chave|início|fim; transcrição refeita = card antigo inativo, histórico mantido. `python -m pscpp.cards [chave]`: um card só, da gravação de tópico mais bem ligada; frente = questão ou "Explique: <tópico>" (a lacuna automática ainda erra o alvo).

- Segmentação: as janelas de R1 viram trechos de 30–120 s, cortados por pausa e mudança de assunto (queda de similaridade entre janelas vizinhas).
- Cada trecho é ligado a tópico, obra/capítulo/página (R2) e questões (R3).
- Tabela `card(id, tipo SP|IA|AUDIO, ref, topico, obra, capitulo, …)`. Para áudio, `ref` = (gravação, início, fim).
- Frente do card de áudio, nesta ordem de preferência:
  1. a questão cobrada que o trecho responde (R3);
  2. uma pergunta-gatilho curta tirada da passagem do livro;
  3. o título do tópico com "explique".
- Verso: o trecho em áudio, a transcrição e a passagem do livro.
- Pronto quando cada tópico com gravação transcrita tem os seus cards de áudio, e não há card duplicado para cópias da mesma gravação.

## R5 · Revisão alternada e familiaridade — ✅ pronto
> `pscpp/revisao.py`, migração 010. Botão "Revisar" no painel do giro (gaveta, 15 cards): SP, áudio e IA intercalados; prioridade vencido FSRS › errada (erro inesperado primeiro) › novo; em dia só completa. SP/IA: responde A–E (grava em `resposta` numa sessão `revisao_card`, fora do Desempenho) e marca 1–4; áudio: frente → ▶ Ouvir (tocador do rodapé, para no fim do trecho) → Mostrar verso (transcrição + passagem do livro) → 1–4. FSRS (`fsrs` 6.3.4) em `card_estado`; cada nota em `card_revisao`. Familiaridade média do dia (1→20%, 2→50%, 3→80%, 4→100%) pré-seleciona o recall do giro (contorno tracejado); a avaliação e o Concluir continuam com o usuário.

- Agendamento por card com FSRS (biblioteca aberta `fsrs`). Familiaridade em 4 níveis, Não lembro · Difícil · Bom · Fácil, gravada em `card_revisao`.
- "Revisar" no painel do giro monta uma sessão do tópico intercalando SP, IA e áudio. Prioridade:
  1. vencidos pelo FSRS;
  2. erradas e erros inesperados (dificuldade da turma);
  3. novos.
- O card de áudio usa o tocador do rodapé com início e fim.
- A familiaridade média da sessão sugere o recall do giro; o usuário confirma ao concluir. O recall continua mandando no intervalo do giro.
- Pronto quando uma sessão de revisão funciona no celular do começo ao fim e os dados aparecem em `card_revisao`.

## R6 · Exportação Anki — ❌ removida (o usuário não usa Anki; tudo fica na plataforma)

## R7 · Consolidar e zipar o acervo (só com OK do usuário) — 📄 relatório pronto, nada executado
> `scripts/acervo_r7.py` → `docs/plataforma/RELATORIO_R7.md` (totais) e `desempenho/r7_plano.csv` (arquivo a arquivo, local). 05/12/2026: 7.929 arquivos, 6.434 cópias idênticas (nome + tamanho + hash de amostra), 155 GB liberáveis; fica a cópia da pasta datada mais recente.

- Cada gravação única fica em 1 cópia; 155 GB são cópias em pastas datadas.
- O plano mostra o que seria mantido, o que é cópia idêntica (mesmo nome, tamanho e hash) e quanto liberaria. Nada é apagado sem confirmação explícita, item por item ou em lote aprovado.

## Ordem e dependências
- R1 → R2 (automáticas) → R3 → R4 → R5 (sob demanda), com R7 independente.
- R1 a R5 começam com o que já está transcrito e se atualizam a cada lote.
- R5 funciona desde já para cards SP e IA, que não dependem de transcrição.
