from collections import deque

import pytest

from pizza_bot.__main__ import create_dispatcher
from pizza_bot.service import OrderService
from pizza_bot.sqlite_storage import SQLiteStorage


class FakeMessenger:
    def __init__(self):
        self.events = []
        self.batches = deque()
        self.polls = []
        self.next_id = 100

    async def send_message(self, chat_id, text, reply_markup=None):
        self.next_id += 1
        self.events.append(("send", chat_id, text, reply_markup))
        return self.next_id

    async def delete_message(self, chat_id, message_id):
        self.events.append(("delete", chat_id, message_id))

    async def answer_callback_query(self, callback_query_id):
        self.events.append(("answer", callback_query_id))

    async def get_updates(self, offset, timeout):
        self.polls.append((offset, timeout))
        return self.batches.popleft() if self.batches else []


@pytest.fixture
def messenger():
    return FakeMessenger()


@pytest.fixture
def storage(tmp_path):
    database = SQLiteStorage(tmp_path / "orders.sqlite3")
    yield database
    database.close()


@pytest.fixture
def service(storage):
    return OrderService(storage)


@pytest.fixture
def dispatcher(messenger, service):
    return create_dispatcher(messenger, service)
