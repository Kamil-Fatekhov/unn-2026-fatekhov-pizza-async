from unittest.mock import AsyncMock, Mock

from pizza_bot.dispatcher import Dispatcher
from pizza_bot.models import Message, Update


async def test_calls_only_first_matching_handler():
    skipped = Mock(handle=AsyncMock())
    skipped.can_handle.return_value = False
    selected = Mock(handle=AsyncMock())
    selected.can_handle.return_value = True
    later = Mock(handle=AsyncMock())
    update = Update(1)

    await Dispatcher((skipped, selected, later)).dispatch(update)

    skipped.can_handle.assert_called_once_with(update)
    skipped.handle.assert_not_called()
    selected.handle.assert_called_once_with(update)
    later.can_handle.assert_not_called()
    later.handle.assert_not_called()


async def test_ignores_update_if_no_handler_matches():
    handler = Mock(handle=AsyncMock())
    handler.can_handle.return_value = False

    await Dispatcher((handler,)).dispatch(Update(2))

    handler.handle.assert_not_called()


async def test_routes_new_handler_through_registration():
    help_handler = Mock(handle=AsyncMock())
    help_handler.can_handle.side_effect = lambda update: (
        update.message is not None and update.message.text == "/help"
    )
    update = Update(3, message=Message(10, 1, 77, "/help"))

    await Dispatcher((help_handler,)).dispatch(update)

    help_handler.handle.assert_called_once_with(update)
