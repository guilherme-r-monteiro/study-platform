# 0022. Phone access through Tailscale; agent writes only from the computer

Status: proposed. Date: 2026-12-06.

Satisfies: `SYS_STUDY_LoopbackServer`, `SYS_STUDY_PrivateNetworkAccess`.

## Context

The server has no password. The learner already reaches it from the phone through Tailscale (`tailscale serve`), and never on the local network.
The agent runs on the computer. Writes that change the corpus, the paths or the plugins should not come from another device.

## Decision

- The server binds to 127.0.0.1 only.
- The documented phone access is `tailscale serve --bg 8765`: HTTPS, the devices of the learner only.
- Requests that come through `tailscale serve` carry the Tailscale identity headers. Write operations of the agent group refuse such requests. Study operations accept them.
- The documentation says not to publish the port on the local network.

## Alternatives

- **A password or a token on the server.** Needed for any wider access; not needed for one learner on a private network, and it slows the phone start.
- **Listen on all interfaces.** Exposes a server without a password to the local network.

## Consequences

- The phone works from anywhere on the private network, with HTTPS.
- A slice test checks that a write with the identity headers is refused.
- The exact header names are checked against the Tailscale documentation when slice 8 starts.
