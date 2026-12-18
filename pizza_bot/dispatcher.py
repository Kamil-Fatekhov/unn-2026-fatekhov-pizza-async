from collections.abc import Iterable
from typing import Protocol

from pizza_bot.models import Update


class Handler(Protocol):
    def can_handle(self, update: Update) -> bool: ...

    async def handle(self, update: Update) -> None: ...


class Dispatcher:
    def __init__(self, handlers: Iterable[Handler]) -> None:
        self._handlers = tuple(handlers)

    async def dispatch(self, update: Update) -> None:
        for handler in self._handlers:
            if handler.can_handle(update):
                await handler.handle(update)
                return
