# Roadmap: matriz de maturidade da bibliografia

> Superseded for the target design by [docs/architecture/](../architecture/README.md). This document describes the existing installation and stays as its record.


Objetivo: uma aba que mostra, para toda a bibliografia (obra → capítulo → seção), quanto do estudo está completo. O eixo é sempre a bibliografia: os itens do edital já foram traduzidos em capítulos e seções das obras.

## Níveis de maturidade (por seção)

| Nível | Significa | Fonte |
|---|---|---|
| 0 · Fora | a seção não está no PowerPoint nem na plataforma | obra/seção do edital sem PPT |
| 1 · Na plataforma | o texto está na plataforma, legível em HTML | importado do PPT; o que faltar é completado a partir do livro |
| 2 · Gravado | o usuário gravou a seção lendo em voz alta | azul no PPT (declarado), confirmado pela transcrição × texto |
| 2-IA | há uma versão em áudio por IA, provisória | substituída pela gravação do usuário |
| 3 · Revisado | o usuário está retendo a seção | notas em questões SP/IA e em trechos de gravação |

A ordem de ataque segue os gaps: primeiro os simulados (peso com recência), depois os dados de estudo (acertos, tempo, notas).

## Etapas
1. **PPTs importados** (`pscpp/bibliografia.py`, migração 011): seções, parágrafos em HTML e o estado de leitura pela cor (azul gravado, cinza pulado, preto pendente; vermelho e roxo guardados à parte). Cópia local em `bibliografia_ppt/` (fora do git), trazida do desktop por SSH.
1b. **Obras sem PPT direto do livro** (`pscpp/livros.py`, `python -m pscpp.livros importar`): 19 arquivos, títulos pela fonte (negrito/corpo maior) ou, nas páginas escaneadas, pelas linhas do OCR; tudo entra como pendente. Com isso 99,6% do peso da prova tem texto na plataforma (faltam SQUAT e TABUAS, sem arquivo). PNA vol. III está em OCR de duas colunas embaralhado: precisa de novo OCR por coluna.
2. **Leitor e aba Matriz.** Leitor da bibliografia em HTML (o PDF sai da plataforma) e a matriz obra × capítulo, colorida por nível e ponderada pelo peso da prova.
3. **Nível 2 confirmado.** Cruzamento transcrições × seções do PPT, no lugar do PDF. O que falta no PPT é completado a partir do livro.
4. **Gravar pela plataforma:**
   - gravar em cima de uma seção, no celular ou no PC;
   - transcrição automática;
   - versões (substituir sem perder a anterior);
   - anotações em qualquer recurso.
5. **Sessão de estudo única:**
   - escuta passiva do que é novo;
   - leitura + gravação do pendente;
   - revisão ativa (SP, IA, trechos de gravação com nota);
   - tudo puxado pelos gaps.
6. **Banco IA balanceado.** Geração em lote, com verificação às cegas, priorizando conteúdo novo e pouco coberto. É independente das outras etapas.
7. **Voz por IA (experimental).** Voz clonada a partir das gravações do usuário e roteiro no estilo dele. Fica a decidir quem escreve o roteiro.

## Regras
- Livros, PPTs, áudios e questões do curso ficam locais (gitignored). Uso pessoal.
- Áudios originais nunca são apagados. Substituir uma gravação cria uma nova versão.
- A transcrição é feita só pelo algoritmo (faster-whisper), na GPU remota quando houver.
- Desempenho continua só com simulados.
