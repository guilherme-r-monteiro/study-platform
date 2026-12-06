from pydantic import BaseModel

from organon.api.network_guard import came_through_private_network, is_agent_write
from organon.api.registry import Client, OperationSpec


class Empty(BaseModel):
    pass


def _spec(who: set[Client], writes: bool) -> OperationSpec:
    return OperationSpec(
        name="x",
        who=frozenset(who),
        writes=writes,
        handler=lambda body: Empty(),
        input_model=Empty,
        output_model=Empty,
        test=False,
        takes_context=False,
    )


def test_header_names_ignore_case() -> None:
    assert came_through_private_network({"Tailscale-User-Login": "a"})
    assert came_through_private_network({"tailscale-user-login": "a"})
    assert came_through_private_network({"TAILSCALE-USER-NAME": "a"})
    assert not came_through_private_network({"x-other": "a"})


def test_agent_write_flag() -> None:
    assert is_agent_write(_spec({"agent"}, True))
    assert not is_agent_write(_spec({"web"}, True))
    assert not is_agent_write(_spec({"agent"}, False))
