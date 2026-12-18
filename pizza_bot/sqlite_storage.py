import sqlite3
from pathlib import Path

from pizza_bot.models import Order


class SQLiteStorage:
    def __init__(self, path: str) -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(path)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute(
            "CREATE TABLE IF NOT EXISTS orders ("
            "user_id INTEGER PRIMARY KEY, chat_id INTEGER NOT NULL, "
            "state TEXT NOT NULL, pizza TEXT, size TEXT, drink TEXT, "
            "message_id INTEGER)"
        )
        self._connection.commit()

    def get(self, user_id: int) -> Order | None:
        row = self._connection.execute(
            "SELECT user_id, chat_id, state, pizza, size, drink, message_id "
            "FROM orders WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if row is None:
            return None
        return Order(
            user_id=row["user_id"],
            chat_id=row["chat_id"],
            state=row["state"],
            pizza=row["pizza"],
            size=row["size"],
            drink=row["drink"],
            message_id=row["message_id"],
        )

    def save(self, order: Order) -> None:
        with self._connection:
            self._connection.execute(
                "INSERT INTO orders "
                "(user_id, chat_id, state, pizza, size, drink, message_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(user_id) DO UPDATE SET "
                "chat_id=excluded.chat_id, state=excluded.state, pizza=excluded.pizza, "
                "size=excluded.size, drink=excluded.drink, "
                "message_id=excluded.message_id",
                (
                    order.user_id,
                    order.chat_id,
                    order.state,
                    order.pizza,
                    order.size,
                    order.drink,
                    order.message_id,
                ),
            )

    def close(self) -> None:
        self._connection.close()
