from collections import deque
from collections.abc import Callable, Hashable
from typing import TypeVar

T = TypeVar("T")


def _queues_by_key(items: list[T], key: Callable[[T], Hashable]) -> dict[Hashable, deque[T]]:
    queues: dict[Hashable, deque[T]] = {}
    for item in items:
        queues.setdefault(key(item), deque()).append(item)
    return queues


def _next_key(queues: dict[Hashable, deque[T]], previous: Hashable | None) -> Hashable:
    order = list(queues)
    start = order.index(previous) + 1 if previous in queues else 0
    rotated = order[start:] + order[:start]
    others = [name for name in rotated if name != previous]
    return max(others or rotated, key=lambda name: len(queues[name]))


def mix_block(items: list[T], key: Callable[[T], Hashable]) -> list[T]:
    queues = _queues_by_key(items, key)
    mixed: list[T] = []
    previous: Hashable | None = None
    while queues:
        previous = _next_key(queues, previous)
        mixed.append(queues[previous].popleft())
        if not queues[previous]:
            del queues[previous]
    return mixed
