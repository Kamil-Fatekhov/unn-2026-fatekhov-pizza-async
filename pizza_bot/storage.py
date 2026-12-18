from typing import Protocol

from pizza_bot.models import Order


class Storage(Protocol):
    def get(self, user_id: int) -> Order | None: ...

    def save(self, order: Order) -> None: ...

    def close(self) -> None: ...
