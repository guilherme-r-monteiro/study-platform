from collections.abc import Mapping
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from organon.api.registry import OperationSpec

TAILSCALE_HEADERS = ("tailscale-user-login", "tailscale-user-name")
SERVER_PAGE_HOSTS = ("127.0.0.1", "localhost")
PRIVATE_NETWORK_WRITE_MESSAGE = "Agent write operations are allowed only from the computer."


def came_through_private_network(headers: Mapping[str, str]) -> bool:
    present = {name.lower() for name in headers}
    return any(name in present for name in TAILSCALE_HEADERS)


def came_from_server_page(headers: Mapping[str, str], port: int) -> bool:
    origins = {f"http://{host}:{port}" for host in SERVER_PAGE_HOSTS}
    origin = next((value for name, value in headers.items() if name.lower() == "origin"), None)
    return origin in origins and not came_through_private_network(headers)


def is_agent_write(spec: "OperationSpec") -> bool:
    return "agent" in spec.who and spec.writes
