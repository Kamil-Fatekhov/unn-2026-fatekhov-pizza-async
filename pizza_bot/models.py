from dataclasses import dataclass


@dataclass(frozen=True)
class Message:
    chat_id: int
    message_id: int
    user_id: int
    text: str | None = None


@dataclass(frozen=True)
class CallbackQuery:
    id: str
    user_id: int
    data: str | None
    message: Message | None


@dataclass(frozen=True)
class Update:
    update_id: int
    message: Message | None = None
    callback_query: CallbackQuery | None = None


@dataclass(frozen=True)
class Order:
    user_id: int
    chat_id: int
    state: str
    pizza: str | None = None
    size: str | None = None
    drink: str | None = None
    message_id: int | None = None
