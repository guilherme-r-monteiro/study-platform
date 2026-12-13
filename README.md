# Plataforma de estudo PSCPP

Plataforma pessoal de preparação para o exame de praticante de prático (PSCPP, nov/2027). Ela junta:
- o plano de giros (repetição espaçada por tópico);
- a bibliografia inteira em texto, legível no celular;
- as gravações próprias, com transcrição local;
- a revisão em cards (FSRS);
- o desempenho nos simulados.

**Para o Claude que continua o trabalho em outro computador:**
1. Leia este arquivo.
2. Depois leia `CLAUDE.md` (regras do projeto, busca, pastas e plataforma).
3. Depois leia `docs/plataforma/MODELO_dados.md` (modelo de dados e o que está pronto).

## Install and start

Organon needs Python 3.12. Run these commands in the root folder of the clone.

Windows (PowerShell):

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
organon setup
organon serve
```

The file `organon.bat` runs `organon serve` in the same environment.

macOS and Linux:

```bash
python3.12 -m venv .venv
. .venv/bin/activate
pip install -e .
organon setup
organon serve
```

- The server listens on http://127.0.0.1:8770 only. `ORGANON_PORT` sets another port; `organon serve --port N` also sets it.
- The data stays in `ORGANON_HOME` (default `~/.organon`).
- The API description is at http://127.0.0.1:8770/api/v1/openapi.json.
- `organon api <operation> --json '<body>'` runs one operation without the server.
- For the tests, install the extra: `pip install -e ".[dev]"`, then run `python -m pytest`.

## Use on the phone

Use Tailscale to open Organon on the phone. Tailscale is a private network.

1. Install Tailscale on the computer and on the phone. Use the same account on both.
2. On the computer, start the share: `tailscale serve --bg 8770`.
3. On the phone, open the address that `tailscale serve status` shows.
4. To stop the share, run `tailscale serve --https=443 off`.

- Warning: do not open the port on the local network or the internet. Do not bind the server to another address. Organon has no password.
- Requests through Tailscale can study. They cannot change the corpus, the paths or the plugins.

## Switch to Organon

One command runs Organon on port 8765 and the existing server on port 8775. Both listen on 127.0.0.1 only.

1. To switch, run: `copy /y plataforma-organon.bat plataforma.bat`
2. To go back, run: `copy /y plataforma-anterior.bat plataforma.bat`

- `tailscale serve --bg 8765` stays the same. The phone opens the existing screens through `/legacy/` on the same port.
- The switch does not change the agenda of the existing subject. The topic cycles stay in the existing interface.

## O que este repositório tem, e o que fica fora

Este repositório tem o código, os testes, as migrações, os documentos de conceito e os prompts.

Ficam **fora** (direitos autorais ou dados pessoais grandes). Existem só no PC original, em `Pilot\Base_PSCPP` e `Pilot\`:

| Fora do git | O que é | Como recriar |
|---|---|---|
| `desempenho/desempenho.sqlite` | banco da plataforma: giros, respostas, transcrições, seções da bibliografia, atividade | copiar do PC original; o esquema sai de `pscpp/migracoes` + `pscpp/vistas` |
| `indice/`, `fontes/`, `pdf_extra/` | livros convertidos e índice de busca | `scripts/` de ingestão a partir dos PDFs (ver CLAUDE.md) |
| `bibliografia_ppt/` | PowerPoints de estudo (cores = estado de leitura) | copiar do PC original |
| `questoes/gabaritos/`, `questoes/simulados_gerados/`, `desempenho/curso/` | questões e gabaritos do curso, simulados gerados | uso pessoal, nunca no git |
| gravações (`Pilot\...`, `Pilot 2027\Gravações Plataforma`) | áudios próprios | nunca apagar nem reescrever sem OK |
| `piloto/questoes_piloto.md` e os exemplos do curso em `traducao/glossario.csv` | texto do curso | retirados desta cópia |

Sem o banco, a plataforma abre vazia e os testes rodam igual (eles usam bancos temporários).

## Rodar

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pytest -q testes       # 59 testes
.venv\Scripts\python.exe plataforma.py              # http://127.0.0.1:8765
```

- O banco padrão é `desempenho/desempenho.sqlite`. A variável `PSCPP_DB` aponta outro.
- A transcrição usa faster-whisper local; o modelo fica em `indice/modelos/whisper`.

## Telas

| Tela | Para quê |
|---|---|
| **Hoje** | giros do dia, com cronômetro, recall e concluir giro. Mostra também o estudo livre que fechou giro nos últimos 7 dias. |
| **Tópico** (`#matriz/t:ID`) | Texto · Ouvir · Revisar · Gravar, tudo do tópico num lugar só |
| **Matriz** | bibliografia por peso na prova e estado (gravado, ouvido, pulado, pendente), lacunas mais cobradas, % do áudio transcrito, conferir pares |
| **Leitor** (`#matriz/s:ID`) | texto da seção com ▶ no parágrafo já gravado, Revisar, Revisar capítulo e Gravar no celular, questões e tópicos ligados |
| **Planejamento / Simulados / Desempenho / Acervo** | fila projetada, simulados, acerto (só respostas de simulado) e gravações |

## Estado em 05/12/2026 e próximos passos

- **Pronto:** tudo o que estava em `docs/plataforma/MODELO_dados.md` §7. Os commits da história original estão resumidos lá e nos roadmaps de `docs/plataforma/`.
- **Transcrição do acervo:** 18% das horas. Ela rodava no notebook2 (GPU), por túnel SSH reverso para a porta 8765, e na CPU local.
- **Perguntas em aberto ao usuário:**
  - o que significam o vermelho e o roxo nos PowerPoints (hoje não contam nem como gravado nem como pendente);
  - os dois PPTs de A1045 (IMO-SOLAS e Escada Consolidado): duplicados?
  - os mapeamentos incertos: PNA.pptx, Manobrabilidade Mesquita → MN21, NCA MET → NCA3, IMO Fadiga → MSC1598;
  - se as leis devem ser divididas por artigo.
- **Depois:** anotações por seção.

## Regras que valem sempre (resumo; o detalhe está em CLAUDE.md)

- Livros, questões e gabaritos do curso, PPTs e áudios ficam fora do git. Nunca a marca d'água com CPF.
- Não usar o nome "Simulados Práticos"; questões geradas por IA ficam sempre separadas das do curso (SP).
- Transcrição só pelo faster-whisper, nunca pelo Claude.
- Nunca apagar ou reescrever áudio original sem OK.
- A plataforma não tem senha:
  - escuta só em 127.0.0.1;
  - o acesso de fora é só pelo Tailscale ou por túnel SSH;
  - nunca abrir na rede local.
- Interface:
  - texto mínimo;
  - só %;
  - todo número rastreável no banco;
  - estilo náutico.
- A planilha de giros só é editada numa cópia.
- Commits terminam com a linha `Co-Authored-By` do modelo em uso.
