---
name: simulado
description: Gera um simulado PSCPP inédito (caderno + gabarito comentado em PDF) a partir da bibliografia indexada na Base PSCPP, com N questões das matérias/obras pedidas, no estilo da banca, verificadas às cegas por agentes independentes. Use quando o usuário pedir "crie um simulado", "gere N questões de <matéria>", "simulado de TUG e Meteorologia", etc.
---

# Skill "simulado" – gerador de simulados da Base PSCPP

Base: `C:\Users\marce\ArquivosMarcelo\Pilot\Base_PSCPP` (leia o `CLAUDE.md` de lá se ainda não leu nesta sessão).
Rode tudo a partir dessa pasta com o Python do `.venv` e `PYTHONIOENCODING=utf-8`:
`cd "C:/Users/marce/ArquivosMarcelo/Pilot/Base_PSCPP" && PYTHONIOENCODING=utf-8 HF_HUB_DISABLE_SYMLINKS_WARNING=1 .venv/Scripts/python.exe scripts/simulado.py ...`

## 0. Contestações pendentes (sempre, antes de gerar)
`.venv/Scripts/python.exe -m pscpp.feedback pendentes` lista as questões que o usuário contestou na plataforma (botão "Contestar"), com enunciado, gabarito, comentário e trechos-fonte. Para cada uma:
1. Leia o motivo e confira na fonte (`fontes\COD.md`, páginas indicadas) se ele procede.
2. Aja **uma vez**, onde o erro nasce: regra nova ou mais clara em `questoes\prompts\gerador.md` (ou `verificador.md`, se o verificador deveria ter pegado), ajuste em `scripts\validar_questoes.py` se for checável por código, ou nota nesta skill. Registre a lição em uma linha em `questoes\prompts\licoes.md` (motivo → regra). Não reescreva a questão antiga no banco.
3. `.venv/Scripts/python.exe -m pscpp.feedback processar ID --acao "o que mudou e onde"`. Processada não volta.
Se o motivo não procede, processe com `--acao "não procede: …"` e conte ao usuário no resumo final (a questão continua fora do acerto até ele clicar em "Voltar a contar").
Nada de contestações pendentes → siga. Os geradores leem `gerador.md` atualizado; não passe o texto das contestações para os verificadores.

## 1. Entender o pedido
Extraia: **N** (nº de questões; padrão 10), **matérias** (nomes, algarismos do Anexo 2-A I–VII, códigos de obra), **fontes** (opcional: restringir a obras/bibliografias específicas), **pasta de saída** (opcional; padrão `Pilot\Pilot 2027\Simulados\Simulados IA`) e **tipos** (opcional; padrão = mistura da banca).
- Se não souber mapear uma matéria, rode `simulado.py materias` e escolha; só pergunte ao usuário se continuar ambíguo.
- "Conteúdo completo"/matérias fora da base: `novo` avisa as que não têm fonte. Diga ao usuário que ficaram de fora e ofereça ingerir a obra (fase F7: incluir em `catalogo.json` + `scripts\ingest.py --only COD`).
- N > 20 dispara muitos agentes (≈ N/10 geradores + N/5 verificadores): confirme com o usuário antes.

## 2. Selecionar páginas
`simulado.py novo --n N [--materias ...] [--fontes ...]` → cria `questoes\simulados_gerados\NNN\` com `pacote_K.md` (lotes de até 10 questões) e imprime `PASTA=...`. Anote NNN e a qtd. de questões por lote.

**Pedido restrito a um trecho de UMA obra** ("capítulo 3 do SBG", "item 2.26 da NORMAM-311", "seções 2.4 e 2.5 do MET-PIANC"): use `--fontes COD` com uma destas opções, em vez de sortear páginas:
- `--secao 2.26` · `--secao 2.4 2.5` · `--secao "Capítulo 42"`: seção(ões) numerada(s) ou capítulo inteiro. Capítulo funciona onde há rótulo capítulo-página (NORMAMs, Miguens, Arte Naval) ou seções N.1…; sem isso o comando avisa.
- `--de "título" [--ate "título seguinte"]`: para capítulos sem número no corpo (ex.: SBG "Managing pressure" até "Managing zero"). Pegue os títulos no sumário (`Grep` em `fontes\COD.md`).
- `--paginas INI-FIM`: páginas do PDF (último recurso; páginas inteiras).
O comando imprime `Trecho: … PDF p.X–Y (… págs., … palavras), começa em "…"`. **Confira** o início e a faixa contra o sumário da obra antes de gerar. Se errou (ex.: TUG, cujo cap. 2 tem partes A/B/C), refaça com `--de/--ate` ou `--paginas` e apague a pasta errada. O pacote já autoriza várias questões por página. Se avisar "trecho curto", diga ao usuário que detalhes podem se repetir entre questões. Em `{TIPOS}`, uma ordenação cai bem em trechos históricos ou de procedimento.

## 3. Gerar (agentes em paralelo, um por lote)
Para cada lote K, leia `questoes\prompts\gerador.md`, substitua `{QTD}` (questões do lote), `{PASTA}` (caminho absoluto), `{LOTE}` (K), `{NUM}` (NNN) e `{TIPOS}`, e lance um Agent (general-purpose) com esse texto. Lance todos na mesma mensagem.
`{TIPOS}` – distribua pela tabela da banca, arredondando (≥1 "correta" por lote): correta 56%, INCORRETA 14%, afirmativas I–V 14%, V/F 8%, cálculo 5% (só se a página tiver dado numérico), ordenação 3%. Ex. para 6: "4 'assinale a correta', 1 'assinale a INCORRETA', 1 afirmativas I–V".
Ao terminar, confira que existe `questoes_K.json` para cada lote (`simulado.py status NNN`).

## 4. Juntar
`simulado.py juntar NNN` → `questoes.json` (ids `IA-NNN-01…`, letras equilibradas, validador). Se o validador acusar erro, corrija você mesmo no `questoes.json` (sem enfraquecer a questão) e revalide com `scripts\validar_questoes.py <PASTA>\questoes.json`.

## 5. Verificar às cegas (agentes em paralelo)
`scripts\verificacao.py exportar <PASTA> --lotes L` com L = ceil(N/5) → `verificar_1..L.md`.
Para cada lote, preencha `questoes\prompts\verificador.md` (`{PASTA}`, `{LOTE}`, `{NUM}`) e lance um Agent; todos na mesma mensagem. **Você não passa respostas ao verificador.**
Depois: `scripts\verificacao.py registrar <PASTA>` (aprovada = mesma letra + única defensável + sem problemas graves).

## 6. Uma rodada de reparo
Para as reprovadas: leia as divergências (`questoes.json` → `verificacao`), e conserte você mesmo (ou com um agente gerador usando as páginas não usadas do `pacote_K.md`) — ajuste o detalhe ambíguo ou troque a questão. Volte o status para "pendente", rode `verificacao.py exportar <PASTA> --lotes 1 --pendentes`, um verificador novo, e `registrar`. O que ainda falhar fica fora do PDF (o render só usa aprovadas); informe ao usuário.

## 7. Finalizar
`simulado.py finalizar NNN [--saida DIR]` → `Simulado_IA_NNN_caderno.pdf` e `_gabarito.pdf` (marca neutra "SIMULADO IA / Base PSCPP") copiados para a pasta de saída.
Depois, leve as aprovadas para a plataforma: `.venv/Scripts/python.exe scripts/desempenho.py registrar-ia NNN` e `scripts/desempenho.py classificar` (origem 'IA', separadas das questões do curso). Elas aparecem em **Simulados** (IA-NNN) e no botão "Questões" da sessão do tópico de giro da mesma obra/capítulo. Envie os PDFs com SendUserFile e resuma: nº de questões aprovadas/pedidas, contestações tratadas no passo 0, obras usadas, matérias sem fonte, termos novos de glossário sugeridos pelos geradores (para o usuário confirmar em `traducao\termos_manuais.csv`).

## Regras
- Nunca use `questoes\gabaritos`, `questoes\teste` nem PDFs de Simulados Práticos como fonte de questões. Nada de logo/marca do curso; nada de CPF.
- Questões só com fatos rastreáveis a `trechos_fonte` literais; páginas já usadas em `questoes\geradas.jsonl` são evitadas automaticamente.
- Disco C: está quase cheio – não gere arquivos grandes fora da pasta do simulado.
