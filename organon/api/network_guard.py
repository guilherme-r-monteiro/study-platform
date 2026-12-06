from collections.abc import Mapping

from organon.api.registry import OperationSpec

TAILSCALE_HEADERS = ("tailscale-user-login", "tailscale-user-name")
PRIVATE_NETWORK_WRITE_MESSAGE = "Agent write operations are allowed only from the computer."


def came_through_private_network(headers: Mapping[str, str]) -> bool:
    present = {name.lower() for name in headers}
    return any(name in present for name in TAILSCALE_HEADERS)


def is_agent_write(spec: OperationSpec) -> bool:
    return "agent" in spec.who and spec.writes
