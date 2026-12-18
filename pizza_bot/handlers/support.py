import asyncio
from dataclasses import replace
from typing import cast

from pizza_bot.catalog import OPTIONS, keyboard
from pizza_bot.messenger import Messenger
from pizza_bot.models import CallbackQuery, Message, Order, Update
from pizza_bot.service import OrderService, text


def can_choose(update: Update, service: OrderService, state: str | None = None) -> bool:
    callback = update.callback_query
    if callback is None or callback.message is None or callback.data is None:
        return False
    order = service.get(callback.user_id)
    return (
        order is not None
        and (state is None or order.state == state)
        and callback.data in OPTIONS.get(order.state, {})
    )


def selected_choice(
    update: Update, service: OrderService
) -> tuple[CallbackQuery, Message, Order, str]:
    callback = cast(CallbackQuery, update.callback_query)
    message = cast(Message, callback.message)
    order = cast(Order, service.get(callback.user_id))
    order = replace(order, chat_id=message.chat_id, message_id=None)
    return callback, message, order, cast(str, callback.data)


async def send_order(messenger: Messenger, service: OrderService, order: Order) -> None:
    message_id = await messenger.send_message(
        order.chat_id, text(order), keyboard(order.state)
    )
    service.set_message(order, message_id)


async def finish_choice(
    messenger: Messenger,
    service: OrderService,
    callback: CallbackQuery,
    message: Message,
    order: Order,
) -> None:
    results = await asyncio.gather(
        messenger.delete_message(message.chat_id, message.message_id),
        send_order(messenger, service, order),
        messenger.answer_callback_query(callback.id),
        return_exceptions=True,
    )
    for result in results:
        if isinstance(result, BaseException):
            raise result
