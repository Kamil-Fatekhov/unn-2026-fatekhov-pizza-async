from itertools import product

import pytest

from pizza_bot.catalog import PIZZAS as PIZZA_CATALOG
from pizza_bot.handlers.drink import DrinkChoiceHandler
from pizza_bot.handlers.pizza import PizzaChoiceHandler
from pizza_bot.models import CallbackQuery, Message, Update

PIZZAS = {
    "margherita": "Маргарита",
    "pepperoni": "Пепперони",
    "four_cheese": "Четыре сыра",
    "hawaiian": "Гавайская",
    "napoletano": "Неаполитанская",
}
SIZES = {"small": "Маленькая", "medium": "Средняя", "large": "Большая"}
DRINKS = {
    "juice": "Сок",
    "mors": "Морс",
    "tea": "Чай",
    "cola": "Кола",
    "none": "Без напитка",
}


async def click(
    dispatcher, messenger, service, user_id, chat_id, data, callback_id="callback"
):
    order = service.get(user_id)
    message_id = order.message_id
    messenger.events.clear()
    await dispatcher.dispatch(
        Update(
            1,
            callback_query=CallbackQuery(
                callback_id, user_id, data, Message(chat_id, message_id, 999)
            ),
        )
    )
    return messenger.events


async def test_shared_callback_code_routes_by_saved_order_state(
    dispatcher, messenger, service, monkeypatch
):
    monkeypatch.setitem(PIZZA_CATALOG, "cola", "Пицца Кола")
    pizza = PizzaChoiceHandler(messenger, service)
    drink = DrinkChoiceHandler(messenger, service)
    shared = Update(
        2, callback_query=CallbackQuery("cola", 77, "cola", Message(10, 123, 999))
    )

    assert not pizza.can_handle(shared)
    assert not drink.can_handle(shared)

    await dispatcher.dispatch(Update(1, message=Message(10, 1, 77, "/start")))
    assert pizza.can_handle(shared)
    assert not drink.can_handle(shared)
    await dispatcher.dispatch(shared)
    assert service.get(77).state == "size"
    assert not pizza.can_handle(shared)
    assert not drink.can_handle(shared)

    await click(dispatcher, messenger, service, 77, 10, "large")
    assert not pizza.can_handle(shared)
    assert drink.can_handle(shared)
    events = await click(dispatcher, messenger, service, 77, 10, "cola")

    assert [event[0] for event in events] == ["delete", "send", "answer"]
    assert "Пицца: Пицца Кола" in events[1][2]
    assert "Напиток: Кола" in events[1][2]
    assert service.get(77).state == "summary"


@pytest.mark.parametrize("pizza,size,drink", list(product(PIZZAS, SIZES, DRINKS)))
async def test_all_75_orders_have_three_calls_per_click_and_correct_summary(
    dispatcher, messenger, service, pizza, size, drink
):
    await dispatcher.dispatch(Update(1, message=Message(-1009, 1, 77, "/start")))
    assert len(messenger.events) == 1
    assert messenger.events[0][0:2] == ("send", -1009)
    assert messenger.events[0][2].strip()
    for index, data in enumerate((pizza, size, drink)):
        before = service.get(77)
        events = await click(
            dispatcher, messenger, service, 77, -1009, data, f"click-{index}"
        )
        assert len(events) == 3
        assert [event[0] for event in events] == ["delete", "send", "answer"]
        assert events[0] == ("delete", -1009, before.message_id)
        assert events[1][1] == -1009
        assert events[2] == ("answer", f"click-{index}")
    summary = messenger.events[1][2]
    assert all(
        label in summary for label in (PIZZAS[pizza], SIZES[size], DRINKS[drink])
    )
    assert service.get(77).state == "summary"
    assert service.get(77).pizza == pizza
    assert service.get(77).size == size
    assert service.get(77).drink == drink


@pytest.mark.parametrize("completed_steps", [0, 1, 2, 3])
async def test_start_resets_every_stage_and_completed_order(
    dispatcher, messenger, service, completed_steps
):
    await dispatcher.dispatch(Update(1, message=Message(10, 1, 77, "/start")))
    for data in ("pepperoni", "large", "cola")[:completed_steps]:
        await click(dispatcher, messenger, service, 77, 10, data)
    messenger.events.clear()

    await dispatcher.dispatch(Update(1, message=Message(10, 2, 77, "/start")))

    order = service.get(77)
    assert order.state == "pizza"
    assert (order.pizza, order.size, order.drink) == (None, None, None)
    assert len(messenger.events) == 1
    assert messenger.events[0][0] == "send"
    buttons = messenger.events[0][3]["inline_keyboard"]
    assert {button["callback_data"] for row in buttons for button in row} == set(PIZZAS)


@pytest.mark.parametrize("text", [None, "hello", " /start", "/start ", "/help"])
async def test_only_exact_start_starts_order(dispatcher, messenger, service, text):
    await dispatcher.dispatch(Update(1, message=Message(10, 1, 77, text)))

    assert messenger.events == []
    assert service.get(77) is None


async def test_group_users_are_isolated_by_callback_sender(
    dispatcher, messenger, service
):
    await dispatcher.dispatch(Update(1, message=Message(-100, 1, 77, "/start")))
    await dispatcher.dispatch(Update(1, message=Message(-100, 2, 88, "/start")))
    original_other = service.get(88)

    await click(dispatcher, messenger, service, 77, -100, "hawaiian")

    assert service.get(77).pizza == "hawaiian"
    assert service.get(77).state == "size"
    assert service.get(88) == original_other
    assert service.get(999) is None
    assert messenger.events[1][1] == -100


@pytest.mark.parametrize("kind", ["unknown", "wrong_step", "other_user"])
async def test_invalid_callbacks_do_not_modify_order_or_send_menu(
    dispatcher, messenger, service, kind
):
    await dispatcher.dispatch(Update(1, message=Message(-100, 1, 77, "/start")))
    original = service.get(77)
    message_id = original.message_id
    callback = CallbackQuery(
        "ignored",
        88 if kind == "other_user" else 77,
        "unknown"
        if kind == "unknown"
        else "large"
        if kind == "wrong_step"
        else "pepperoni",
        Message(-100, message_id, 999),
    )
    messenger.events.clear()

    await dispatcher.dispatch(Update(1, callback_query=callback))

    assert service.get(77) == original
    assert messenger.events == [("answer", "ignored")]


@pytest.mark.parametrize("chat_id,message_id", [(-100, 9001), (-200, 9002)])
async def test_valid_choice_uses_ids_from_current_callback(
    dispatcher, messenger, service, chat_id, message_id
):
    await dispatcher.dispatch(Update(1, message=Message(-100, 1, 77, "/start")))
    messenger.events.clear()

    await dispatcher.dispatch(
        Update(
            1,
            callback_query=CallbackQuery(
                "choice", 77, "pepperoni", Message(chat_id, message_id, 999)
            ),
        )
    )

    assert [event[0] for event in messenger.events] == ["delete", "send", "answer"]
    assert messenger.events[0] == ("delete", chat_id, message_id)
    assert messenger.events[1][1] == chat_id
    assert messenger.events[2] == ("answer", "choice")
    assert service.get(77).state == "size"
    assert service.get(77).pizza == "pepperoni"
    assert service.get(77).chat_id == chat_id


@pytest.mark.parametrize("data", [None, "unknown", "margherita"])
async def test_callback_without_message_or_order_is_acknowledged(
    dispatcher, messenger, data
):
    await dispatcher.dispatch(
        Update(1, callback_query=CallbackQuery("inline", 77, data, None))
    )

    assert messenger.events == [("answer", "inline")]


async def test_start_in_new_chat_replaces_users_current_chat(
    dispatcher, messenger, service
):
    await dispatcher.dispatch(Update(1, message=Message(-100, 1, 77, "/start")))
    await dispatcher.dispatch(Update(1, message=Message(77, 2, 77, "/start")))
    messenger.events.clear()

    await click(dispatcher, messenger, service, 77, 77, "napoletano")

    assert service.get(77).chat_id == 77
    assert service.get(77).pizza == "napoletano"
    assert messenger.events[1][1] == 77
