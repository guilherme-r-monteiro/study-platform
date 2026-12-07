# 0016. Browser plugin parts in sandboxed frames; server parts in worker processes

Status: proposed. Date: 2026-12-06.

Satisfies: `SYS_STUDY_ToolEmbed`, `SYS_STUDY_ItemTypePlugin`, `SYS_STUDY_CodeSandbox`, `SYS_STUDY_RichText`.

## Context

Plugins come from agents, not from a reviewed catalog. The server has no password and listens on the loopback address.
A plugin view must not read the session, call the API or send data to the network. A slow or broken plugin must not stop the server.

## Decision

- **Browser parts** run in an `iframe` with `sandbox="allow-scripts"` (opaque origin). The server sends plugin files with a content security policy that blocks network access and loads scripts only from the plugin folder. The server rejects API requests with the origin `null`. The frame talks to the page only through the message protocol.
- **Server parts** run in one worker process per plugin, with JSON lines on standard input and output. The worker gets a clean environment and the plugin folder as its working folder. Each request has a time limit, and a memory limit where the operating system has one.
- The server part is not a security sandbox. The contract prefers browser parts and grade recipes. The install response names each server part.

## Update 2026-12-06: confirmation of server parts

The learner decided that a plugin with a server part needs a confirmation in the web interface before it can run.

- `install_plugin` runs only the static package checks on such a plugin, so that no plugin code runs. It registers the plugin with the state `awaiting_confirmation` and names each server part in the response.
- The worker checks run after the learner confirms. They use the memory limit and the time limits of the plugin workers. A failed check rejects the plugin.
- `enable_plugin` refuses a plugin in this state with the typed error `plugin_not_confirmed` (status 409).
- The web interface lists the plugins that wait for a confirmation, with their server parts, their license and the report of the checks. The learner confirms or rejects each one. Only the operation `confirm_plugin`, sent from the web interface of the computer, changes the state to `confirmed`.
- `confirm_plugin` refuses requests that come through the private network (the Tailscale identity headers) and requests without the `Origin` of the server. This stops an accidental confirmation by an agent. It is not a security boundary against an agent that sends forged headers.
- A plugin without a server part needs no confirmation.

## Alternatives

- **Run plugin modules in the page.** Simple, but a plugin can read the session and call the API.
- **Containers for server parts.** Strong isolation, but Docker on the computer of the learner is a large dependency, and Windows makes it harder.
- **WebAssembly for server parts (WASI).** Strong isolation, but most useful libraries (SymPy, audio models) do not run there yet.

## Consequences

- A plugin view or tool cannot leak data or change records.
- The learner must trust a plugin with a server part, as with an editor extension, and confirms it in the web interface before it runs.
