# Plataforma de estudos PSCPP — proposta de arquitetura (v2)

> Superseded for the target design by [docs/architecture/](../architecture/README.md). This document describes the existing installation and stays as its record.


*Versão 2, 05/12/2026, após os seus ajustes. Acompanha `wireframe.html`, que tem as telas. Nada aqui está implementado ainda, exceto o que já existe na Base_PSCPP: o RAG, os simulados, a base de desempenho e o painel.*

## Objetivo

Uma plataforma **local**, que roda só na sua máquina em `http://127.0.0.1:8765`. Aos poucos ela substitui as planilhas de controle, uma de cada vez:

- O que pode ser automático vira **processo recorrente**: inventário e minutagem das gravações, transcrição, recálculo de domínio, agenda de giros.
- O que é decisão sua vira **tela**: giros do dia, sessão por tópico, planejamento, simulados, desempenho.
- O Claude continua sendo o parceiro de conversa. Ele **lê e escreve na mesma base** pelas skills, sem agentes nem API embutidos na plataforma.

## Princípios

1. **Uma fonte de verdade**: um SQLite (`desempenho/desempenho.sqlite`), com migrações versionadas. As planilhas continuam valendo até cada controle migrar. Na transição, a plataforma só lê delas.
2. **Tudo no Git**, menos o que é pessoal ou protegido: banco, PDFs, áudios e questões do curso ficam no `.gitignore`. O código e os testes vão para o Git.
3. **Testável**: regras de negócio em funções puras (priorização, correção, agenda), cobertas por `pytest`. A API ganha testes de integração com um banco de exemplo.
4. **Simples de rodar**: um comando (`plataforma.bat`) ou uma tarefa agendada do Windows, sem Docker e sem serviços na nuvem.
5. **Questões do curso e questões da IA sempre separadas**, nos dados e na tela.
6. **Todo número é rastreável no banco.** Acerto = acertos ÷ respostas, sem ponderação escondida. Na tela aparecem só percentuais e contagens, sem rótulos qualitativos nem textos explicativos. Toda análise interpretativa é feita pelo Claude, e só quando você perguntar.
7. **Interface enxuta:** só títulos e cabeçalhos de coluna, nada de subtítulos ou legendas descritivas.

## Stack proposta

| Camada | Escolha | Por quê |
|---|---|---|
| Linguagem | Python 3.12 (o `.venv` atual) | Já roda o RAG, a extração e a base de desempenho. |
| Web/API | **FastAPI** + Uvicorn | Rotas tipadas, validação, testes fáceis (`TestClient`). Substitui o `servidor.py` atual. |
| Telas | HTML com **Jinja2** + **HTMX** + JS puro para gráficos em SVG | Sem etapa de build e sem Node, fácil de manter. O painel atual é reaproveitado. |
| Banco | **SQLite** (WAL) + migrações SQL numeradas | Um arquivo, cópia de segurança trivial. Aguenta tranquilo milhões de linhas. |
| PDFs | Leitor padrão do Windows | Um botão abre o arquivo local no leitor padrão. Sem visualizador embutido. |
| Transcrição | **faster-whisper** (modelo `small` ou `medium`, int8, CPU) | Código aberto (MIT), roda offline, entende português. |
| Voz (TTS) | **Piper** (voz genérica pt-BR, rápida em CPU) ou **XTTS-v2**/**F5-TTS** (clonagem da sua voz com poucos minutos de amostra; uso pessoal, licença não comercial) | Gera os áudios das perguntas da prova oral (ver abaixo). |
| Tarefas recorrentes | Agendador de Tarefas do Windows → `python -m pscpp tarefas` | Sem serviço residente. Roda de hora em hora e de madrugada. |
| Qualidade | `pytest`, `ruff` | Testes antes de cada commit. |

## Módulos (pacote `pscpp/`)

```
pscpp/
  dados/        conexão, migrações, repositórios (consultas SQL em um lugar só)
  conteudo/     edital (Anexo 2-A), obras, capítulos, páginas  ← já existe (desempenho.py / catálogo)
  questoes/     banco de questões: curso (SP) e IA (IA-NNN), correção, importação da planilha
  dominio/      cálculo de domínio por tópico  ← dominio.py atual
  agenda/       algoritmo de priorização + giros adaptativos (fila do dia, semana, roadmap)
  sessoes/      sessão de estudo: timer, o que foi visto (páginas, áudios, questões), registro do giro
  audio/        inventário das gravações, duração, ligação áudio → tópico, transcrição
  oral/         perguntas → áudio (TTS) numa pasta para o celular; respostas do celular → transcrição → avaliação
  busca/        RAG atual (search.py)
  web/          FastAPI: rotas JSON + páginas
  tarefas/      jobs recorrentes (varrer pastas, transcrever, recalcular, backup)
testes/
```

## Telas (wireframe v2)

| Tela | Conteúdo |
|---|---|
| Hoje | Os giros previstos e vencidos. Um clique no tópico abre a sessão dele. Não há "tempo disponível": você estuda o que der. |
| Sessão | Uma sessão por tópico de giro: cronômetro, botão para abrir o PDF na página, questões do tópico e "concluir giro". Ao concluir, o giro é registrado e a agenda recalculada. |
| Planejamento | Caminho crítico e roadmap dos próximos 14 dias, do mês e até a prova. É gerado pelo algoritmo e muda a cada sessão, resposta ou giro concluído. |
| Simulados | Curso e IA, resolvidos em HTML e corrigidos pelo gabarito, gravando na base. |
| Desempenho | Drill-down: geral → matéria → item do edital → obra/capítulo → questão → cada resposta. Cada nível mostra acerto, acerto nas últimas 15, contagem, peso e série histórica. |
| Acervo | Obras (páginas, PDF), gravações (minutagem automática) e giros por obra. |

## Algoritmo da agenda (só dados do banco)

- **Intervalo do próximo giro** = sua escala (1, 1, 1, 1, 4, 8, 10, 15, 20… dias) × fator pelo acerto do tópico: ≥ 85% → ×2; 70–85% → ×1; 55–70% → ×0,7; < 55% → ×0,5. Teto: 15% dos dias que faltam para a prova.
- **Ordem do dia** = peso do tópico nas questões × (1 − acerto) × atraso relativo (dias desde o último giro ÷ intervalo).
- Os parâmetros ficam numa tabela de configuração, versionada, e o cálculo tem testes. Cada item da agenda guarda os números que o geraram, para qualquer data poder ser reconstituída.

## Tarefas automáticas

| Tarefa | Frequência | O que faz |
|---|---|---|
| Varrer gravações | De hora em hora | Acha `.m4a` novos nas pastas de gravação e lê a duração (minutagem). Liga o áudio ao tópico pelo nome do arquivo e põe na fila de transcrição. |
| Transcrever | De madrugada, com limite de horas | faster-whisper na fila, por prioridade: tópicos da agenda primeiro. |
| Recalcular | Depois de cada resposta, sessão ou import | Domínio → fila de prioridades → agenda. |
| Backup | Diário | Copia o `.sqlite` com data e mantém os últimos 14. |

**Sobre o volume de áudio:** são 7.929 arquivos `.m4a`, 172,6 GB, cerca de 56 MB por hora (amostra de 1 h). Isso dá na ordem de **3.000 horas** de áudio, se não houver duplicatas. A máquina não tem GPU dedicada (Core 7 150U, 16 GB). Estimativas no processador:

- `small`: ~4–8× mais rápido que o tempo real, ou seja, 400–750 h de processamento para tudo;
- `medium`: ~1–2×.

Conclusão: transcrever **por prioridade e sem duplicatas**, não tudo de uma vez. O disco C: tem **10,9 GB livres**; o texto ocupa pouco, mas o modelo `medium` ocupa ~1,5 GB.

## Prova oral (sem aba; gravação e escuta continuam no celular)

1. A plataforma escolhe um trecho da obra ligado a um tópico da fila.
2. Gera a pergunta em texto. Hoje isso é feito por mim, numa skill, e gravado no banco. A plataforma não chama API.
3. Converte a pergunta em áudio (TTS) e salva numa pasta que vai para o celular.
4. Você ouve no celular, responde de cabeça e grava a resposta. Quando o arquivo volta para a pasta de respostas, a varredura o encontra e o faster-whisper transcreve.
5. A resposta fica **"aguardando avaliação"**. Quando você pedir, eu leio as pendentes no banco, comparo com o trecho da fonte e gravo nota, lacunas e comentário. O resultado entra no domínio do tópico, como **origem "oral"**.

## Migração dos controles (uma planilha por vez)

| Hoje (planilha) | Na plataforma | Como migra |
|---|---|---|
| Base Simulados | Banco de questões + respostas | Já importado (F8). Depois disso, os simulados são feitos em HTML. |
| Giro de Tópicos / Carga Diária | Agenda + sessões | Importar o histórico. A agenda passa a ser adaptativa ao seu desempenho. |
| Minutagem / Gestão da Bibliografia / Controle de Páginas | Acervo (automático) | Tarefa de varredura + registro de páginas nas sessões. |
| Revisões / Planejamento de Estudo | Planejamento | Importar e passar a editar na tela. |

## Skills para o Claude (proposta)

| Skill | Para quê |
|---|---|
| `simulado` (existe) | Gerar simulados verificados. Passa a gravar direto no banco e publicar na aba Simulados. |
| `pscpp-dados` | Mapa do banco, consultas prontas e regras ("curso ≠ IA"; nunca alterar planilhas). Garante respostas consistentes sobre seu desempenho. |
| `plano-de-estudos` | Ler a fila e o histórico, propor e ajustar o plano da semana, explicar o porquê de cada prioridade. |
| `avaliar-oral` | Avaliar respostas orais pendentes contra o trecho da fonte, com uma rubrica fixa. |
| `revisar-erros` | Pegar os erros recentes de um tópico, explicar com a fonte e gerar questões de reforço. |
| `ingerir-material` | Novo livro, nova gravação, novo simulado do curso → base e plataforma. |
