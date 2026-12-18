from typing import Protocol

from pizza_bot.models import Update


class Messenger(Protocol):
    async def get_updates(self, offset: int, timeout: int) -> list[Update]: ...

    async def send_message(
        self, chat_id: int, text: str, reply_markup: dict[str, object] | None = None
    ) -> int: ...

    async def delete_message(self, chat_id: int, message_id: int) -> None: ...

    async def answer_callback_query(
        self, callback_query_id: str, text: str | None = None
    ) -> None: ...
