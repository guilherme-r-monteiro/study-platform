# Modelo de dados: tudo cruzado pela bibliografia

> Superseded for the target design by [docs/architecture/](../architecture/README.md). This document describes the existing installation and stays as its record.


Proposta para revisarmos juntos (05/12/2026). Objetivo: abrir **Hoje**, fazer a sessão planejada e, dentro de cada
tópico, ter tudo para gabaritá-lo sem navegar. Estudo fora do plano (pela Bibliografia ou pelo Desempenho) também
conta, para o plano não repetir o que já foi feito.

## 1. O eixo: a seção da bibliografia

```
obra ──< capítulo ──< SEÇÃO ──< parágrafo
```

- A **seção** (título → próximo título) é a unidade de conhecimento. Tudo se liga a ela. Já existe:
  - `biblio_secao` e `biblio_paragrafo`, vindos do PPT ou do livro;
  - 99,6% do peso da prova tem texto.
- O **tópico do giro** é a unidade do *plano*: um grupo de seções (`topico_secao`). O plano escolhe tópicos; o
  conhecimento é medido nas seções.

## 2. O que se liga à seção

| Ligação | Tabela | Como |
|---|---|---|
| Tópico ↔ seção | `topico_secao` | gravações do tópico que cobrem a seção + título do tópico × seção (na obra) |
| Gravação ↔ parágrafo | `biblio_ouvido` | janela de 45 s da transcrição × parágrafo (cosseno ≥ limite) |
| Questão ↔ seção | `questao_secao` | enunciado + alternativa correta × parágrafos da obra (BM25) |
| Card ↔ seção | `card` (R4) | card de questão → seção da questão; card de áudio → parágrafos ouvidos |
| Gravação nova ↔ seção | *a criar* | gravada no leitor, em cima da seção: ligação direta, sem adivinhar |

As ligações por adivinhação (cosseno, BM25) ficam marcadas com a origem e o score. O que você confirmar ou
gravar direto vence.

## 3. Um registro só de atividade (a criar)

Hoje cada coisa grava num lugar: `resposta`, `card_revisao`, `sessao_estudo`, `giro_topico`. Proposta:

```
atividade(id, quando, tipo, secao, topico, sessao, duracao_s, resultado, ref)
  tipo: leitura | gravacao | questao | revisao_card | giro
  ref:  id da resposta / card_revisao / gravação / sessão (o registro original continua onde está)
```

- Toda atividade leva às **seções** que tocou:
  - leitura: a seção aberta, com tempo mínimo;
  - questão: `questao_secao`;
  - gravação: os parágrafos ouvidos ou a seção onde foi gravada.
- Desempenho continua só com simulados (`resposta` de simulado). `atividade` é o diário de estudo.

## 4. Estado por seção (derivado, nunca digitado)

```
secao_estado(secao, nivel, ultima_exposicao, exposicoes, acerto_questoes, familiaridade)
  nível 0 fora · 1 texto na plataforma · 2 gravado (azul ∪ ouvido ∪ gravado aqui) · 3 revisado (questões e cards em dia)
```

## 5. Plano que não repete (a regra que dá confiança ao plano)

- O próximo giro de um tópico sai do estado das **suas seções**, não só do último giro concluído.
- Se você estudou fora do plano ≥ X% das seções do tópico, isso conta como exposição. Pode ser:
  - leitura, gravação ou questões;
  - a partir da Bibliografia, do Desempenho ou de outra tela.
- Com isso a data do tópico anda e ele não aparece de novo amanhã.
- Exposição parcial (< X%) não conta como giro. Ela só mantém as seções tocadas mais "frescas" para a revisão de cards.
- X a calibrar (proposta: 60% dos caracteres do tópico).

## 6. Telas

- **Hoje → tópico** (uma tela só para gabaritar o tópico):
  - **Texto:** as seções do tópico no leitor, com ▶ no parágrafo que já tem gravação;
  - **Ouvir:** gravações do tópico, suas ou de IA, em ordem;
  - **Revisar:** questões SP/IA e trechos de áudio, nota 1–4;
  - **Gravar:** em cima da seção pendente, atualizando o nível na hora.
  - Concluir o giro como hoje.
- **Bibliografia (Matriz):** o mesmo leitor pelo eixo da obra. Cada seção tem:
  - status;
  - ▶ por parágrafo;
  - questões e tópicos;
  - e, depois, Gravar e Revisar esta seção.
- **Desempenho:** cada obra/capítulo com erro abre as seções e questões no leitor. O que você estuda dali entra em
  `atividade`.
- Celular primeiro: o leitor é texto corrido, legível offline no futuro (para ler na estrada).

## 7. O que já está pronto e o que falta

- **Pronto:**
  - seções e parágrafos (PPT + livro);
  - ouvido (nível 2 pela transcrição);
  - tópico ↔ seção;
  - questão ↔ seção;
  - leitor com ▶, questões e tópicos;
  - botão **Ler** no giro;
  - só **Revisar**.
- **Pronto em 05/12 (commit e9b72a5):**
  - `leitura` + vista `atividade` (migração 014);
  - estado da seção derivado (`pscpp/atividade.py`), mostrado no leitor;
  - plano que não repete: leitura e cards na plataforma cobrindo 60% do texto do tópico fecham um giro.
    As gravações antigas não entram aqui, porque já são os giros da planilha.
- **Pronto em 05/12 (commits 2ece58a e seguinte):**
  - Gravar no leitor (`pscpp/gravar.py`, migração 016): a seção conta como gravada na hora, regravar cria versão
    nova sem apagar a anterior, e a gravação feita ali também fecha giro;
  - Revisar por seção ou capítulo (`/api/biblio/revisao`): questões ligadas às seções e cards de áudio que cobrem
    seus parágrafos; a nota entra na atividade da seção.
  - tela do tópico (`#matriz/t:ID`, botão **Tópico** no giro) com Texto · Ouvir · Revisar · Gravar; Ouvir traz
    também as gravações que a transcrição liga ao texto do tópico (`/api/topico/{id}/ouvir`); Concluir giro abre o
    tópico no Hoje.
  - Hoje mostra, abaixo da lista, os tópicos que o estudo livre tirou da fila nos últimos 7 dias (data do giro e
    próximo), com link para a tela do tópico.
  - A Matriz absorveu a aba Acervo › Cobertura: áudio transcrito, lacunas mais cobradas (peso do capítulo na prova ×
    não gravado, sobre o texto da plataforma), divergências gravação × livro na obra e Conferir pares (calibra
    `limite_coberto`, usado também pelo nível 2). `pscpp/cobertura.py` continua como está; só a tela mudou.
- **Falta:** (próximos passos a combinar)
