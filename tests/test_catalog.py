import pytest

from pizza_bot.service import keyboard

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


@pytest.mark.parametrize(
    "state,expected", [("pizza", PIZZAS), ("size", SIZES), ("drink", DRINKS)]
)
def test_keyboard_contains_exact_labels_and_raw_callback_codes(state, expected):
    markup = keyboard(state)
    buttons = [button for row in markup["inline_keyboard"] for button in row]

    assert len(buttons) == len(expected)
    assert {button["callback_data"]: button["text"] for button in buttons} == expected
    assert all(set(button) == {"text", "callback_data"} for button in buttons)
