from datetime import datetime

_fixed: list[datetime] = []


def now() -> datetime:
    return _fixed[-1] if _fixed else datetime.now().astimezone()


def set_fixed(at: datetime) -> None:
    _fixed[:] = [at]


def reset() -> None:
    _fixed.clear()
