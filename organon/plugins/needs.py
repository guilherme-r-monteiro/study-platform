from enum import StrEnum

from pydantic import BaseModel


class Device(StrEnum):
    phone = "phone"
    computer = "computer"


class Needs(BaseModel):
    devices: list[str] = []
    services: list[str] = []


DEVICE_CAPABILITIES: dict[Device, frozenset[str]] = {
    Device.phone: frozenset({"microphone", "camera", "keyboard"}),
    Device.computer: frozenset({"microphone", "camera", "keyboard", "wide-screen", "midi"}),
}


def can_run(needs: Needs | dict[str, list[str]], device: Device, services_available: set[str]) -> bool:
    checked = Needs.model_validate(needs)
    return set(checked.devices) <= DEVICE_CAPABILITIES[device] and set(checked.services) <= services_available
