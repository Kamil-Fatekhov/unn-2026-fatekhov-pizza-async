import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor

from pizza_bot.config import Config
from pizza_bot.dispatcher import Dispatcher
from pizza_bot.errors import TelegramApiError
from pizza_bot.handlers.drink import DrinkChoiceHandler
from pizza_bot.handlers.pizza import PizzaChoiceHandler
from pizza_bot.handlers.size import SizeChoiceHandler
from pizza_bot.handlers.start import StartHandler
from pizza_bot.handlers.unknown_callback import UnknownCallbackHandler
from pizza_bot.messenger import Messenger
from pizza_bot.polling import LongPolling
from pizza_bot.service import OrderService
from pizza_bot.sqlite_storage import SQLiteStorage
from pizza_bot.telegram import TelegramMessenger


def create_dispatcher(messenger: Messenger, service: OrderService) -> Dispatcher:
    return Dispatcher(
        (
            StartHandler(messenger, service),
            PizzaChoiceHandler(messenger, service),
            SizeChoiceHandler(messenger, service),
            DrinkChoiceHandler(messenger, service),
            UnknownCallbackHandler(messenger, service),
        )
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        config = Config.from_env()
    except ValueError as error:
        raise SystemExit(str(error)) from None
    storage = SQLiteStorage(config.db_path)
    try:
        with ThreadPoolExecutor(max_workers=1) as poll_executor:
            messenger = TelegramMessenger(config.token, config.base_url, poll_executor)
            dispatcher = create_dispatcher(messenger, OrderService(storage))
            asyncio.run(LongPolling(messenger, dispatcher).run())
    except KeyboardInterrupt:
        logging.info("Bot stopped")
    except TelegramApiError as error:
        raise SystemExit(str(error)) from None
    finally:
        storage.close()


if __name__ == "__main__":
    main()
