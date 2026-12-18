import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from urllib.parse import parse_qs

from pizza_bot.__main__ import create_dispatcher
from pizza_bot.config import Config
from pizza_bot.polling import LongPolling
from pizza_bot.service import OrderService
from pizza_bot.sqlite_storage import SQLiteStorage
from pizza_bot.telegram import TelegramMessenger


async def test_full_order_over_local_http_and_sqlite(
    monkeypatch, tmp_path, callback_message_delta=0, callback_chat_id=-100
):
    requests = []
    sent = []
    polls = []
    responses = []
    last_message_id = 500

    class FakeTelegram(BaseHTTPRequestHandler):
        def do_POST(self):
            nonlocal last_message_id
            parameters = parse_qs(
                self.rfile.read(int(self.headers["Content-Length"])).decode()
            )
            requests.append((self.path, parameters))
            method = self.path.rsplit("/", 1)[-1]
            if method == "getUpdates":
                polls.append(parameters)
                index = len(polls)
                if index == 1:
                    result = [
                        {
                            "update_id": 1,
                            "message": {
                                "message_id": 1,
                                "from": {"id": 77},
                                "chat": {"id": -100},
                                "text": "/start",
                            },
                        },
                        {
                            "update_id": 2,
                            "message": {
                                "message_id": 2,
                                "from": {"id": 77},
                                "chat": {"id": -100},
                                "photo": [],
                                "caption": "ignored",
                            },
                        },
                        {
                            "update_id": 3,
                            "edited_message": {
                                "message_id": 3,
                                "from": {"id": 77},
                                "chat": {"id": -100},
                                "text": "/start",
                            },
                        },
                    ]
                elif index <= 4:
                    result = [
                        {
                            "update_id": index + 2,
                            "callback_query": {
                                "id": f"cb-{index}",
                                "from": {"id": 77},
                                "data": ("four_cheese", "medium", "none")[index - 2],
                                "message": {
                                    "message_id": last_message_id
                                    + callback_message_delta,
                                    "from": {"id": 999},
                                    "chat": {"id": callback_chat_id},
                                },
                            },
                        }
                    ]
                else:
                    result = []
            elif method == "sendMessage":
                last_message_id += 1
                sent.append(parameters)
                result = {"message_id": last_message_id}
            else:
                result = True
            body = json.dumps({"ok": True, "result": result}).encode()
            responses.append(result)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass

    server = HTTPServer(("127.0.0.1", 0), FakeTelegram)
    thread = Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    )
    thread.start()
    database = None
    try:
        monkeypatch.setenv("TELEGRAM_TOKEN", "fake-token")
        monkeypatch.setenv(
            "TELEGRAM_BASE_URL", f"http://127.0.0.1:{server.server_port}/custom/api/"
        )
        monkeypatch.setenv("DB_PATH", str(tmp_path / "orders.sqlite3"))
        monkeypatch.setenv("NO_PROXY", "127.0.0.1")
        monkeypatch.setenv("no_proxy", "127.0.0.1")
        config = Config.from_env()
        database = SQLiteStorage(config.db_path)
        service = OrderService(database)
        messenger = TelegramMessenger(config.token, config.base_url)
        polling = LongPolling(messenger, create_dispatcher(messenger, service))

        for _ in range(5):
            await polling.run_once()
            await polling.wait_pending()

        assert polling.offset == 7
        assert [parameters["offset"] for parameters in polls] == [
            ["0"],
            ["4"],
            ["5"],
            ["6"],
            ["7"],
        ]
        assert all(
            path.startswith("/custom/api/botfake-token/") for path, _ in requests
        )
        assert len(sent) == 4
        assert sent[0]["chat_id"] == ["-100"]
        assert all(
            parameters["chat_id"] == [str(callback_chat_id)] for parameters in sent[1:]
        )
        assert all(
            label in sent[-1]["text"][0]
            for label in ("Четыре сыра", "Средняя", "Без напитка")
        )
        methods = [path.rsplit("/", 1)[-1] for path, _ in requests]
        assert methods[:2] == ["getUpdates", "sendMessage"]
        for index in (2, 6, 10):
            assert methods[index] == "getUpdates"
            assert sorted(methods[index + 1 : index + 4]) == [
                "answerCallbackQuery",
                "deleteMessage",
                "sendMessage",
            ]
        assert methods[14:] == ["getUpdates"]
        deleted = [
            parameters["message_id"]
            for path, parameters in requests
            if path.endswith("/deleteMessage")
        ]
        assert deleted == [
            [str(message_id + callback_message_delta)] for message_id in (501, 502, 503)
        ]
        assert all(
            parameters["chat_id"] == [str(callback_chat_id)]
            for path, parameters in requests
            if path.endswith("/deleteMessage")
        )
        assert service.get(77).state == "summary"
        assert service.get(999) is None
    finally:
        if database is not None:
            database.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    assert not thread.is_alive()


async def test_order_uses_current_callback_ids_over_stored_message_ids(
    monkeypatch, tmp_path
):
    await test_full_order_over_local_http_and_sqlite(
        monkeypatch, tmp_path, callback_message_delta=1000, callback_chat_id=-200
    )
