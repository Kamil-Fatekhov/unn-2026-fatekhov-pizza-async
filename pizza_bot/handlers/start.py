from typing import cast

from pizza_bot.handlers.support import send_order
from pizza_bot.messenger import Messenger
from pizza_bot.models import Message, Update
from pizza_bot.service import OrderService


class StartHandler:
    def __init__(self, messenger: Messenger, service: OrderService) -> None:
        self._messenger = messenger
        self._service = service

    def can_handle(self, update: Update) -> bool:
        return update.message is not None and update.message.text == "/start"

    async def handle(self, update: Update) -> None:
        message = cast(Message, update.message)
        order = self._service.start(message.user_id, message.chat_id)
        await send_order(self._messenger, self._service, order)
