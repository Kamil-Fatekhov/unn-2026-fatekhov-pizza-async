import asyncio
import logging
from collections import deque
from collections.abc import Awaitable, Callable
from urllib.error import URLError

from pizza_bot.dispatcher import Dispatcher
from pizza_bot.errors import TelegramApiError
from pizza_bot.messenger import Messenger
from pizza_bot.models import Update

logger = logging.getLogger(__name__)


class LongPolling:
    def __init__(
        self, messenger: Messenger, dispatcher: Dispatcher, timeout: int = 30
    ) -> None:
        self._messenger = messenger
        self._dispatcher = dispatcher
        self._timeout = timeout
        self._queues: dict[int, deque[Update]] = {}
        self._workers: dict[int, asyncio.Task[None]] = {}
        self.offset = 0

    async def _process_user(self, user_id: int) -> None:
        queue = self._queues[user_id]
        try:
            while queue:
                update = queue.popleft()
                try:
                    await self._dispatcher.dispatch(update)
                except Exception as error:
                    logger.error(
                        "Could not process update %d (%s)",
                        update.update_id,
                        type(error).__name__,
                    )
        finally:
            del self._queues[user_id]
            del self._workers[user_id]

    def _enqueue(self, update: Update) -> None:
        event = update.callback_query or update.message
        if event is None:
            return
        user_id = event.user_id
        queue = self._queues.get(user_id)
        if queue is not None:
            queue.append(update)
        else:
            self._queues[user_id] = deque([update])
            self._workers[user_id] = asyncio.create_task(self._process_user(user_id))

    async def run_once(self) -> None:
        updates = await self._messenger.get_updates(self.offset, self._timeout)
        for update in sorted(updates, key=lambda item: item.update_id):
            if update.update_id >= self.offset:
                self._enqueue(update)
                self.offset = update.update_id + 1

    async def wait_pending(self) -> None:
        await asyncio.gather(*self._workers.values())

    async def run(
        self, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
    ) -> None:
        try:
            while True:
                try:
                    await self.run_once()
                except TelegramApiError as error:
                    if not error.retryable:
                        raise
                    logger.warning("Temporary Telegram API error; retrying")
                    await sleep(error.retry_after)
                except (URLError, TimeoutError, ConnectionError):
                    logger.warning("Connection to Telegram failed; retrying")
                    await sleep(3)
        finally:
            await self.wait_pending()
