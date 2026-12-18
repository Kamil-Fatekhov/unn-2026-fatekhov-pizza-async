from unittest.mock import AsyncMock, Mock
from urllib.error import URLError

import pytest

from pizza_bot.models import Message, Update
from pizza_bot.polling import LongPolling


async def test_first_and_repeated_empty_poll_keep_explicit_zero_offset(messenger):
    dispatcher = Mock(dispatch=AsyncMock())
    polling = LongPolling(messenger, dispatcher, timeout=12)

    await polling.run_once()
    await polling.run_once()

    assert messenger.polls == [(0, 12), (0, 12)]
    assert polling.offset == 0
    dispatcher.dispatch.assert_not_awaited()


async def test_received_batch_advances_offset_and_skips_stale_updates(messenger):
    dispatcher = Mock(dispatch=AsyncMock())
    first, second, third = [Update(i, message=Message(10, i, 77)) for i in (5, 6, 7)]
    messenger.batches.extend([[first, second], [second, third]])
    polling = LongPolling(messenger, dispatcher)

    await polling.run_once()
    await polling.run_once()
    await polling.wait_pending()

    assert messenger.polls == [(0, 30), (7, 30)]
    assert [call.args[0] for call in dispatcher.dispatch.await_args_list] == [
        first,
        second,
        third,
    ]
    assert polling.offset == 8


async def test_failed_dispatch_does_not_stall_following_update(messenger):
    first, second = [Update(i, message=Message(10, i, 77)) for i in (5, 6)]
    messenger.batches.append([first, second])
    dispatcher = Mock(dispatch=AsyncMock(side_effect=[RuntimeError("failure"), None]))
    polling = LongPolling(messenger, dispatcher)

    await polling.run_once()
    await polling.wait_pending()

    assert dispatcher.dispatch.await_count == 2
    assert polling.offset == 7


async def test_network_failure_is_retried_with_pause(messenger):
    messenger.get_updates = AsyncMock(side_effect=[URLError("offline"), EOFError()])
    sleep = AsyncMock()
    polling = LongPolling(messenger, Mock())

    with pytest.raises(EOFError):
        await polling.run(sleep=sleep)

    assert messenger.get_updates.await_count == 2
    sleep.assert_awaited_once_with(3)
    assert polling.offset == 0
