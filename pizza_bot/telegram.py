import asyncio
import json
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import Executor
from functools import partial

from pizza_bot.errors import TelegramApiError
from pizza_bot.models import CallbackQuery, Message, Update

__all__ = ["TelegramApiError", "TelegramMessenger"]


def _message(raw: object, user_id: int | None = None) -> Message | None:
    if not isinstance(raw, dict):
        return None
    chat = raw.get("chat")
    sender = raw.get("from")
    if isinstance(sender, dict):
        candidate = sender.get("id")
        if isinstance(candidate, int):
            user_id = candidate
    message_id = raw.get("message_id")
    if (
        not isinstance(chat, dict)
        or not isinstance(chat.get("id"), int)
        or not isinstance(message_id, int)
        or user_id is None
    ):
        return None
    text = raw.get("text")
    return Message(
        chat_id=chat["id"],
        message_id=message_id,
        user_id=user_id,
        text=text if isinstance(text, str) else None,
    )


class TelegramMessenger:
    def __init__(
        self, token: str, base_url: str, poll_executor: Executor | None = None
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/bot{token}"
        self._poll_executor = poll_executor

    def _request(
        self, method: str, parameters: dict[str, str | int], timeout: int = 15
    ) -> object:
        request = urllib.request.Request(
            f"{self._url}/{method}",
            data=urllib.parse.urlencode(parameters).encode("utf-8"),
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read())
        except urllib.error.HTTPError as error:
            status = error.code
            retry_header = (
                error.headers.get("Retry-After", "3") if error.headers else "3"
            )
            try:
                delay = max(1.0, float(retry_header))
            except ValueError:
                delay = 3.0
            error.close()
            raise TelegramApiError(
                f"Telegram API method {method} failed (HTTP {status})",
                retryable=status == 429 or status >= 500,
                retry_after=delay,
            ) from None
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise TelegramApiError(
                f"Telegram API method {method}: invalid JSON"
            ) from None
        if not isinstance(payload, dict):
            raise TelegramApiError(f"Telegram API method {method}: invalid response")
        if payload.get("ok") is not True:
            code = payload.get("error_code")
            retryable = isinstance(code, int) and (code == 429 or code >= 500)
            parameters_value = payload.get("parameters")
            delay = 3.0
            if isinstance(parameters_value, dict):
                retry_after = parameters_value.get("retry_after")
                if isinstance(retry_after, (int, float)) and retry_after > 0:
                    delay = float(retry_after)
            raise TelegramApiError(
                f"Telegram API method {method} failed",
                retryable=retryable,
                retry_after=delay,
            )
        return payload.get("result")

    async def get_updates(self, offset: int, timeout: int) -> list[Update]:
        request = partial(
            self._request,
            "getUpdates",
            {
                "offset": offset,
                "timeout": timeout,
                "limit": 100,
                "allowed_updates": json.dumps(["message", "callback_query"]),
            },
            timeout=timeout + 10,
        )
        result = await asyncio.get_running_loop().run_in_executor(
            self._poll_executor, request
        )
        if not isinstance(result, list):
            raise TelegramApiError("getUpdates returned an invalid result")
        updates: list[Update] = []
        for raw in result:
            if not isinstance(raw, dict) or not isinstance(raw.get("update_id"), int):
                raise TelegramApiError("getUpdates returned an invalid update")
            callback = None
            raw_callback = raw.get("callback_query")
            if isinstance(raw_callback, dict):
                callback_id = raw_callback.get("id")
                sender = raw_callback.get("from")
                if (
                    isinstance(callback_id, str)
                    and isinstance(sender, dict)
                    and isinstance(sender.get("id"), int)
                ):
                    data = raw_callback.get("data")
                    callback = CallbackQuery(
                        id=callback_id,
                        user_id=sender["id"],
                        data=data if isinstance(data, str) else None,
                        message=_message(raw_callback.get("message"), sender["id"]),
                    )
            updates.append(
                Update(
                    update_id=raw["update_id"],
                    message=_message(raw.get("message")),
                    callback_query=callback,
                )
            )
        return updates

    async def send_message(
        self, chat_id: int, text: str, reply_markup: dict[str, object] | None = None
    ) -> int:
        parameters: dict[str, str | int] = {"chat_id": chat_id, "text": text}
        if reply_markup is not None:
            parameters["reply_markup"] = json.dumps(reply_markup, ensure_ascii=False)
        result = await asyncio.to_thread(self._request, "sendMessage", parameters)
        if not isinstance(result, dict):
            raise TelegramApiError("sendMessage returned an invalid message")
        message_id = result.get("message_id")
        if not isinstance(message_id, int):
            raise TelegramApiError("sendMessage returned an invalid message")
        return message_id

    async def delete_message(self, chat_id: int, message_id: int) -> None:
        await asyncio.to_thread(
            self._request,
            "deleteMessage",
            {"chat_id": chat_id, "message_id": message_id},
        )

    async def answer_callback_query(
        self, callback_query_id: str, text: str | None = None
    ) -> None:
        parameters: dict[str, str | int] = {"callback_query_id": callback_query_id}
        if text is not None:
            parameters["text"] = text
        await asyncio.to_thread(self._request, "answerCallbackQuery", parameters)
