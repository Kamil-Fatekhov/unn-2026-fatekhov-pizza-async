import asyncio
import json
from contextlib import suppress
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from queue import Queue
from threading import Thread
from urllib.parse import parse_qs

from pizza_bot.__main__ import create_dispatcher
from pizza_bot.polling import LongPolling
from pizza_bot.service import OrderService
from pizza_bot.sqlite_storage import SQLiteStorage
from pizza_bot.telegram import TelegramMessenger


@dataclass
class Request:
    method: str
    parameters: dict[str, str]
    response: Queue = field(default_factory=Queue)

    def reply(self, result):
        self.response.put({"ok": True, "result": result})


class ControlledAPI:
    def __init__(self):
        self.requests = Queue()
        self.pending = []
        api = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                parameters = {
                    key: values[0] for key, values in parse_qs(body.decode()).items()
                }
                prefix, method = self.path.rsplit("/", 1)
                assert prefix == "/test/botfake-token"
                request = Request(method, parameters)
                api.requests.put(request)
                response = json.dumps(request.response.get(timeout=6)).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                self.wfile.write(response)

            def log_message(self, *_args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = Thread(
            target=self.server.serve_forever, kwargs={"poll_interval": 0.01}
        )
        self.thread.start()

    async def next(self):
        request = await asyncio.to_thread(self.requests.get, True, 4)
        self.pending.append(request)
        return request

    async def quiet(self):
        await asyncio.sleep(0.12)
        assert self.requests.empty()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()


def start(update_id, user_id, chat_id):
    return {
        "update_id": update_id,
        "message": {
            "message_id": update_id,
            "from": {"id": user_id},
            "chat": {"id": chat_id},
            "text": "/start",
        },
    }


def choice(update_id, data, message_id):
    return {
        "update_id": update_id,
        "callback_query": {
            "id": f"cb-{update_id}",
            "from": {"id": 77},
            "message": {"message_id": message_id, "chat": {"id": -100}},
            "data": data,
        },
    }


def assert_poll(request, offset):
    assert request.method == "getUpdates"
    assert request.parameters["offset"] == str(offset)
    assert 5 <= int(request.parameters["timeout"]) <= 60
    assert 1 <= int(request.parameters["limit"]) <= 100
    assert json.loads(request.parameters["allowed_updates"]) == [
        "message",
        "callback_query",
    ]


def assert_choice(requests, update_id, message_id):
    by_method = {request.method: request for request in requests}
    assert len(requests) == 3
    assert set(by_method) == {"deleteMessage", "sendMessage", "answerCallbackQuery"}
    assert by_method["deleteMessage"].parameters == {
        "chat_id": "-100",
        "message_id": str(message_id),
    }
    assert (
        by_method["answerCallbackQuery"].parameters["callback_query_id"]
        == f"cb-{update_id}"
    )
    assert by_method["sendMessage"].parameters["chat_id"] == "-100"
    return by_method


async def test_overlapping_http_requests_and_per_user_ordering(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    api = ControlledAPI()
    storage = SQLiteStorage(":memory:")
    service = OrderService(storage)
    messenger = TelegramMessenger(
        "fake-token", f"http://127.0.0.1:{api.server.server_port}/test"
    )
    polling = LongPolling(messenger, create_dispatcher(messenger, service))
    runner = asyncio.create_task(polling.run())
    try:
        poll = await api.next()
        assert_poll(poll, 0)
        await api.quiet()
        poll.reply([])

        poll = await api.next()
        assert_poll(poll, 0)
        poll.reply([start(1, 77, -100), start(2, 88, -200)])
        calls = [await api.next() for _ in range(3)]
        poll = next(request for request in calls if request.method == "getUpdates")
        assert_poll(poll, 3)
        menus = [request for request in calls if request.method == "sendMessage"]
        assert sorted(request.parameters["chat_id"] for request in menus) == [
            "-100",
            "-200",
        ]
        await api.quiet()

        poll.reply([choice(3, "pepperoni", 801), choice(4, "large", 802)])
        poll = await api.next()
        assert_poll(poll, 5)
        await api.quiet()
        for menu in menus:
            menu.reply({"message_id": 501})

        pizza = assert_choice([await api.next() for _ in range(3)], 3, 801)
        await api.quiet()
        pizza["sendMessage"].reply({"message_id": 502})
        pizza["deleteMessage"].reply(True)
        await api.quiet()
        pizza["answerCallbackQuery"].reply(True)

        size = assert_choice([await api.next() for _ in range(3)], 4, 802)
        await api.quiet()
        size["sendMessage"].reply({"message_id": 503})
        size["deleteMessage"].reply(True)
        size["answerCallbackQuery"].reply(True)

        poll.reply([choice(5, "cola", 803)])
        calls = [await api.next() for _ in range(4)]
        poll = next(request for request in calls if request.method == "getUpdates")
        assert_poll(poll, 6)
        drink = assert_choice(
            [request for request in calls if request is not poll], 5, 803
        )
        summary = drink["sendMessage"].parameters["text"]
        assert all(label in summary for label in ("Пепперони", "Большая", "Кола"))
        await api.quiet()
        drink["sendMessage"].reply({"message_id": 504})
        drink["deleteMessage"].reply(True)
        drink["answerCallbackQuery"].reply(True)
        await polling.wait_pending()
        assert service.get(77).state == "summary"
        assert service.get(88).state == "pizza"
    finally:
        runner.cancel()
        for request in api.pending:
            request.reply([])
        with suppress(asyncio.CancelledError):
            await runner
        storage.close()
        api.close()
