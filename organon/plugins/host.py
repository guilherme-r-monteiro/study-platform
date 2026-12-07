from pydantic import JsonValue

from organon.plugins.core import enable_core_types
from organon.plugins.services import available_services
from organon.plugins.worker_process import Reply
from organon.plugins.workers import pool_for
from organon.settings import Settings, load_settings

__all__ = ["PluginHost", "call_worker", "enable_core_types", "service_available"]


class PluginHost:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def call_worker(
        self, plugin_id: str, version: str, method: str, params: dict[str, JsonValue], timeout_s: float | None = None
    ) -> Reply:
        return pool_for(self._settings.home).call(plugin_id, version, method, params, timeout_s)


def call_worker(
    plugin_id: str, version: str, method: str, params: dict[str, JsonValue], timeout_s: float | None = None
) -> Reply:
    return PluginHost(load_settings()).call_worker(plugin_id, version, method, params, timeout_s)


def service_available(name: str) -> bool:
    return name in available_services()
