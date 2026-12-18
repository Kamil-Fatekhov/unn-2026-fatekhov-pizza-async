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
OPTIONS = {"pizza": PIZZAS, "size": SIZES, "drink": DRINKS}


def keyboard(state: str) -> dict[str, object] | None:
    options = OPTIONS.get(state)
    if options is None:
        return None
    return {
        "inline_keyboard": [
            [{"text": label, "callback_data": value}]
            for value, label in options.items()
        ]
    }
