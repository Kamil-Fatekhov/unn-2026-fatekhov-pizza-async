from dataclasses import replace

from pizza_bot.handlers.support import can_choose, finish_choice, selected_choice
from pizza_bot.messenger import Messenger
from pizza_bot.models import Update
from pizza_bot.service import OrderService


class DrinkChoiceHandler:
    def __init__(self, messenger: Messenger, service: OrderService) -> None:
        self._messenger = messenger
        self._service = service

    def can_handle(self, update: Update) -> bool:
        return can_choose(update, self._service, "drink")

    async def handle(self, update: Update) -> None:
        callback, message, order, value = selected_choice(update, self._service)
        await finish_choice(
            self._messenger,
            self._service,
            callback,
            message,
            replace(order, drink=value, state="summary"),
        )
