from dataclasses import replace

from pizza_bot.catalog import DRINKS, PIZZAS, SIZES, keyboard
from pizza_bot.models import Order
from pizza_bot.storage import Storage

__all__ = ["DRINKS", "PIZZAS", "SIZES", "OrderService", "keyboard", "text"]


def text(order: Order) -> str:
    prompts = {
        "pizza": "Выберите пиццу:",
        "size": "Выберите размер:",
        "drink": "Выберите напиток:",
    }
    if order.state in prompts:
        return prompts[order.state]
    return (
        "Ваш заказ:\n"
        f"Пицца: {PIZZAS.get(order.pizza or '', '')}\n"
        f"Размер: {SIZES.get(order.size or '', '')}\n"
        f"Напиток: {DRINKS.get(order.drink or '', '')}"
    )


class OrderService:
    def __init__(self, storage: Storage) -> None:
        self._storage = storage

    def start(self, user_id: int, chat_id: int) -> Order:
        order = Order(user_id=user_id, chat_id=chat_id, state="pizza")
        self._storage.save(order)
        return order

    def get(self, user_id: int) -> Order | None:
        return self._storage.get(user_id)

    def set_message(self, order: Order, message_id: int) -> Order:
        saved = replace(order, message_id=message_id)
        self._storage.save(saved)
        return saved
