from typing import cast

from pizza_bot.handlers.support import can_choose
from pizza_bot.messenger import Messenger
from pizza_bot.models import CallbackQuery, Update
from pizza_bot.service import OrderService


class UnknownCallbackHandler:
    def __init__(self, messenger: Messenger, service: OrderService) -> None:
        self._messenger = messenger
        self._service = service

    def can_handle(self, update: Update) -> bool:
        return update.callback_query is not None and not can_choose(
            update, self._service
        )

    async def handle(self, update: Update) -> None:
        callback = cast(CallbackQuery, update.callback_query)
        await self._messenger.answer_callback_query(callback.id)
