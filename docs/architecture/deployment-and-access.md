# Deployment and access

The platform installs from its GitHub repository, starts with one command, keeps its data in local files, and listens only on the loopback address.
The phone reaches it through the private network of the learner.

Satisfies: `SYS_STUDY_InstallFromRepo`, `SYS_STUDY_SingleCommandStart`, `SYS_STUDY_LocalData`, `SYS_STUDY_LoopbackServer`, `SYS_STUDY_PrivateNetworkAccess`, `SYS_STUDY_PhoneLayout`.
Components: `CMP_Launcher`, `CMP_Store`, `CMP_WebShell`.
Decisions: [0013](../decisions/0013-one-database-per-subject.md), [0022](../decisions/0022-phone-access-over-tailscale.md).

## 1. Install and start

```mermaid
flowchart TB
    clone[git clone of the repository] --> install[Install command: Python environment and pinned packages]
    install --> models[Model download: embeddings, whisper, text-to-speech, headless browser for the plugin kit]
    models --> start[organon serve]
    start --> server[Server on 127.0.0.1:8765 with the web interface and the API]
    server --> jobs[Job runner starts with the server]
```

| Step | Command | Requirement |
|---|---|---|
| Install | `python -m venv .venv`, then `pip install -e .` with pinned versions; documented in `README.md` for Windows, macOS and Linux | `SYS_STUDY_InstallFromRepo` |
| Models | `organon setup` downloads the model files once and checks their hashes | `SYS_STUDY_InstallFromRepo` |
| Start | `organon serve` starts the server, the web interface and the job runner. On Windows, a `.bat` file runs the same command | `SYS_STUDY_SingleCommandStart` |

The platform has no Docker image and no service that the learner must start apart.

## 2. Local data

```text
<data home>/                     ORGANON_HOME, default: a folder in the home of the user
  registry.json                  subjects and the active path
  plugins/<id>/<version>/        installed plugins
  models/                        model files
  subjects/<subject id>/
    subject.sqlite               the subject database
    backups/                     copies made before each migration
    files/
      raw/                       raw corpus, never changed
      figures/                   extracted figures
      inputs/                    photos, drawings, recordings, videos, MIDI files
      speech/                    generated speech
```

All records of the learner and the corpus are files under the data home (`SYS_STUDY_LocalData`).
The repository never holds this folder. `.gitignore` excludes it when it is inside the clone.
A backup of a subject is a copy of its folder while the server is stopped, or the `backup_subject` operation while it runs.

## 3. Network access

```mermaid
flowchart TB
    phone[Phone browser] --> tailnet[Tailscale private network: only the devices of the learner]
    tailnet --> serve[tailscale serve on the computer: HTTPS]
    serve --> loop[Platform server on 127.0.0.1:8765]
    pc[Browser on the computer] --> loop
    agent[Agent on the computer] --> loop
```

| Rule | Detail | Requirement |
|---|---|---|
| Loopback | The server binds to 127.0.0.1 only. A test checks the bind address | `SYS_STUDY_LoopbackServer` |
| Phone | `README.md` documents `tailscale serve --bg 8765`, which publishes the server over HTTPS to the devices of the learner only, and the command that stops it | `SYS_STUDY_PrivateNetworkAccess` |
| No local network | The documentation says not to open the port on the local network: the platform has no password | `SYS_STUDY_PrivateNetworkAccess` |
| Agent writes | Requests through `tailscale serve` carry the Tailscale identity headers. Write operations of the agent group refuse requests with these headers, so only the computer can change the corpus, the paths and the plugins | [decision 0022](../decisions/0022-phone-access-over-tailscale.md) |
| Phone layout | See [web-interface.md §4](web-interface.md#4-phone-layout) | `SYS_STUDY_PhoneLayout` |

The phone needs the computer to be on, because the server runs there. A session itself needs no agent and no internet.
