import asyncio
from collections.abc import Mapping
from typing import ClassVar

from pizza_bot.catalog import DRINKS, PIZZAS, SIZES, keyboard
from pizza_bot.messenger import Messenger
from pizza_bot.models import Order, Update
from pizza_bot.service import OrderService, text


async def _send_order(
    messenger: Messenger, service: OrderService, order: Order
) -> None:
    message_id = await messenger.send_message(
        order.chat_id, text(order), keyboard(order.state)
    )
    service.set_message(order, message_id)


class StartHandler:
    def __init__(self, messenger: Messenger, service: OrderService) -> None:
        self._messenger = messenger
        self._service = service

    def can_handle(self, update: Update) -> bool:
        return update.message is not None and update.message.text == "/start"

    async def handle(self, update: Update) -> None:
        message = update.message
        if message is None:
            return
        order = self._service.start(message.user_id, message.chat_id)
        await _send_order(self._messenger, self._service, order)


class _ChoiceHandler:
    choices: ClassVar[Mapping[str, str]]

    def __init__(self, messenger: Messenger, service: OrderService) -> None:
        self._messenger = messenger
        self._service = service

    def can_handle(self, update: Update) -> bool:
        callback = update.callback_query
        return (
            callback is not None
            and callback.data is not None
            and callback.data in self.choices
        )

    async def handle(self, update: Update) -> None:
        callback = update.callback_query
        if callback is None:
            return
        message = callback.message
        if message is not None:
            order = self._service.choose(
                callback.user_id, message.chat_id, callback.data
            )
            if order is not None:
                results = await asyncio.gather(
                    self._messenger.delete_message(message.chat_id, message.message_id),
                    _send_order(self._messenger, self._service, order),
                    self._messenger.answer_callback_query(callback.id),
                    return_exceptions=True,
                )
                for result in results:
                    if isinstance(result, BaseException):
                        raise result
                return
        await self._messenger.answer_callback_query(callback.id)


class PizzaChoiceHandler(_ChoiceHandler):
    choices = PIZZAS


class SizeChoiceHandler(_ChoiceHandler):
    choices = SIZES


class DrinkChoiceHandler(_ChoiceHandler):
    choices = DRINKS


class UnknownCallbackHandler:
    def __init__(self, messenger: Messenger) -> None:
        self._messenger = messenger

    def can_handle(self, update: Update) -> bool:
        return update.callback_query is not None

    async def handle(self, update: Update) -> None:
        callback = update.callback_query
        if callback is not None:
            await self._messenger.answer_callback_query(callback.id)
