import ast
from pathlib import Path

from pizza_bot.__main__ import create_dispatcher
from pizza_bot.models import CallbackQuery, Message, Order, Update
from pizza_bot.service import OrderService
from pizza_bot.sqlite_storage import SQLiteStorage


async def test_sqlite_reopen_preserves_fsm_and_continues_without_start(
    tmp_path, messenger
):
    path = str(tmp_path / "nested" / "orders.sqlite3")
    first = SQLiteStorage(path)
    try:
        service = OrderService(first)
        dispatcher = create_dispatcher(messenger, service)
        await dispatcher.dispatch(Update(1, message=Message(-100, 1, 77, "/start")))
        order = service.get(77)
        await dispatcher.dispatch(
            Update(
                2,
                callback_query=CallbackQuery(
                    "pizza", 77, "four_cheese", Message(-100, order.message_id, 999)
                ),
            )
        )
        before = service.get(77)
    finally:
        first.close()
    second = SQLiteStorage(path)
    try:
        service = OrderService(second)
        assert service.get(77) == before
        messenger.events.clear()
        await create_dispatcher(messenger, service).dispatch(
            Update(
                3,
                callback_query=CallbackQuery(
                    "size", 77, "medium", Message(-100, before.message_id, 999)
                ),
            )
        )
        assert service.get(77).state == "drink"
        assert service.get(77).pizza == "four_cheese"
        assert service.get(77).size == "medium"
        assert [event[0] for event in messenger.events] == ["delete", "send", "answer"]
    finally:
        second.close()


async def test_upsert_preserves_other_user_and_supports_large_ids(storage):
    first = Order(user_id=2**40, chat_id=-(2**40), state="pizza", message_id=123)
    second = Order(
        user_id=88, chat_id=-100, state="size", pizza="pepperoni", message_id=9
    )
    storage.save(first)
    storage.save(second)
    changed = Order(
        user_id=2**40,
        chat_id=10,
        state="summary",
        pizza="hawaiian",
        size="large",
        drink="none",
    )

    storage.save(changed)

    assert storage.get(2**40) == changed
    assert storage.get(88) == second
    assert storage.get(999) is None


async def test_sqlite_import_is_confined_to_storage_adapter():
    package = Path(__file__).resolve().parents[1] / "pizza_bot"
    importing = []
    for path in package.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            if any(name == "sqlite3" or name.startswith("sqlite3.") for name in names):
                importing.append(path.name)
    assert importing == ["sqlite_storage.py"]
