import io
import json
from unittest.mock import Mock
from urllib.error import HTTPError
from urllib.parse import parse_qs

import pytest

from pizza_bot.models import CallbackQuery, Message, Update
from pizza_bot.telegram import TelegramApiError, TelegramMessenger


def mock_response(monkeypatch, payload):
    opener = Mock(
        side_effect=lambda *_args, **_kwargs: io.BytesIO(json.dumps(payload).encode())
    )
    monkeypatch.setattr("urllib.request.urlopen", opener)
    return opener


async def test_first_and_repeated_empty_get_updates_send_all_required_parameters(
    monkeypatch,
):
    opener = mock_response(monkeypatch, {"ok": True, "result": []})
    messenger = TelegramMessenger("fake-token", "http://localhost:9000/custom/")

    assert await messenger.get_updates(0, 30) == []
    assert await messenger.get_updates(0, 30) == []

    assert opener.call_count == 2
    for call in opener.call_args_list:
        request = call.args[0]
        assert (
            request.full_url == "http://localhost:9000/custom/botfake-token/getUpdates"
        )
        assert request.get_method() == "POST"
        parameters = parse_qs(request.data.decode())
        assert parameters["offset"] == ["0"]
        assert 5 <= int(parameters["timeout"][0]) <= 60
        assert 1 <= int(parameters["limit"][0]) <= 100
        assert json.loads(parameters["allowed_updates"][0]) == [
            "message",
            "callback_query",
        ]
        assert call.kwargs["timeout"] > int(parameters["timeout"][0])


@pytest.mark.parametrize("message_sender", [{"id": 999}, {}, None])
async def test_raw_updates_use_chat_id_and_callback_from_id(
    monkeypatch, message_sender
):
    mock_response(
        monkeypatch,
        {
            "ok": True,
            "result": [
                {
                    "update_id": 1,
                    "message": {
                        "message_id": 5,
                        "from": {"id": 77},
                        "chat": {"id": -100},
                        "text": "/start",
                    },
                },
                {
                    "update_id": 2,
                    "callback_query": {
                        "id": "cb",
                        "from": {"id": 88},
                        "data": "pepperoni",
                        "message": {
                            "message_id": 6,
                            "from": message_sender,
                            "chat": {"id": -100},
                        },
                    },
                },
                {
                    "update_id": 3,
                    "message": {
                        "message_id": 7,
                        "from": {"id": 77},
                        "chat": {"id": -100},
                        "photo": [],
                        "caption": "ignored",
                    },
                },
                {
                    "update_id": 4,
                    "edited_message": {
                        "message_id": 8,
                        "from": {"id": 77},
                        "chat": {"id": -100},
                        "text": "/start",
                    },
                },
            ],
        },
    )

    updates = await TelegramMessenger("fake-token", "http://test.invalid").get_updates(
        0, 30
    )

    assert updates == [
        Update(1, message=Message(-100, 5, 77, "/start")),
        Update(
            2,
            callback_query=CallbackQuery(
                "cb", 88, "pepperoni", Message(-100, 6, 999 if message_sender else 88)
            ),
        ),
        Update(3, message=Message(-100, 7, 77)),
        Update(4),
    ]


async def test_send_message_serializes_inline_keyboard_and_returns_message_id(
    monkeypatch,
):
    opener = mock_response(monkeypatch, {"ok": True, "result": {"message_id": 123}})
    markup = {"inline_keyboard": [[{"text": "Без напитка", "callback_data": "none"}]]}
    messenger = TelegramMessenger("fake-token", "http://test.invalid")

    result = await messenger.send_message(-100, "Выберите напиток 👋", markup)

    assert result == 123
    parameters = parse_qs(opener.call_args.args[0].data.decode())
    assert parameters["chat_id"] == ["-100"]
    assert parameters["text"] == ["Выберите напиток 👋"]
    assert json.loads(parameters["reply_markup"][0]) == markup
    assert "parse_mode" not in parameters


async def test_delete_and_answer_use_correct_methods_and_parameters(monkeypatch):
    opener = mock_response(monkeypatch, {"ok": True, "result": True})
    messenger = TelegramMessenger("fake-token", "http://test.invalid")

    await messenger.delete_message(-100, 321)
    await messenger.answer_callback_query("query-77")

    first, second = [call.args[0] for call in opener.call_args_list]
    assert first.full_url.endswith("/deleteMessage")
    assert parse_qs(first.data.decode()) == {"chat_id": ["-100"], "message_id": ["321"]}
    assert second.full_url.endswith("/answerCallbackQuery")
    assert parse_qs(second.data.decode()) == {"callback_query_id": ["query-77"]}


@pytest.mark.parametrize("status,retryable", [(401, False), (429, True), (503, True)])
async def test_http_failure_is_classified_without_token_leak(
    monkeypatch, status, retryable
):
    body = io.BytesIO(b"sensitive-test-token")
    failure = HTTPError(
        "http://x/botsensitive-test-token/getUpdates",
        status,
        "sensitive-test-token",
        None,
        body,
    )
    monkeypatch.setattr("urllib.request.urlopen", Mock(side_effect=failure))

    with pytest.raises(TelegramApiError) as error:
        await TelegramMessenger(
            "sensitive-test-token", "http://test.invalid"
        ).get_updates(0, 30)

    assert "sensitive-test-token" not in str(error.value)
    assert error.value.retryable is retryable
    assert body.closed
