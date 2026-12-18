# Асинхронный бот заказа пиццы

Telegram-бот для выбора пиццы на Python 3.12+. Работает на стандартной библиотеке
без aiogram; состояние диалога хранится в SQLite.

## Сценарий

Команда `/start` открывает выбор пиццы. Затем пользователь выбирает размер
и напиток кнопками и получает итог с выбранными названиями. Доступны пять пицц,
три размера и пять вариантов напитка, включая «Без напитка»: всего 75 комбинаций.
Повторный `/start` сбрасывает выбор, другой текст игнорируется.

Состояние связано с Telegram `user_id`. После перезапуска бот продолжает диалог
с сохранённого шага. Для корректного нажатия бот удаляет сообщение с нажатой
кнопкой, отправляет следующий шаг и подтверждает callback.

## Архитектура

Long polling запускает один `getUpdates` за раз. После приёма пачки он
обновляет `offset` до последнего принятого ID + 1 и сразу начинает следующий опрос.
Пустая пачка оставляет `offset` прежним. Каждый пользователь получает свою очередь,
поэтому шаги его заказа выполняются последовательно, а заказы разных пользователей
продвигаются одновременно. При нажатии кнопки `deleteMessage`, `sendMessage`
и `answerCallbackQuery` запускаются вместе. Следующий шаг пользователя ждёт
завершения всех трёх запросов.

Диспетчер передаёт обновление первому
зарегистрированному обработчику, чей метод `can_handle` его принимает.
Каждый обработчик находится в отдельном файле в `pizza_bot/handlers/`.
Обработчики выбора проверяют в `can_handle` текущий этап заказа из SQLite
и принадлежность кода кнопки к каталогу этого этапа. Метод `handle` выполняет
подтверждённый переход. Новый обработчик подключается в `create_dispatcher`
в `pizza_bot/__main__.py`.
Telegram-адаптер выполняет HTTP-запросы через `urllib` в рабочих потоках.
Цикл `asyncio` координирует запросы через интерфейс `Messenger`, у опроса выделен
свой поток. Для запуска используй `python -m pizza_bot` или `python main.py`.

## Конфигурация и запуск

| Переменная | Значение |
| --- | --- |
| `TELEGRAM_TOKEN` | Обязательный токен бота |
| `TELEGRAM_BASE_URL` | Базовый адрес API, по умолчанию `https://api.telegram.org` |
| `DB_PATH` | Файл SQLite, по умолчанию `data/orders.sqlite3` |

При заданном `TELEGRAM_BASE_URL` все запросы отправляются именно на этот адрес.
Конфигурация читается из окружения процесса; `.env` автоматически не загружается.

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
$env:TELEGRAM_TOKEN = "ваш-токен"
.\.venv\Scripts\python.exe -m pizza_bot
```

Linux / macOS:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
export TELEGRAM_TOKEN='ваш-токен'
python -m pizza_bot
```

Для остановки нажмите Ctrl+C.

## Проверки

```sh
make install
make check
```

`make check` запускает Ruff format, Ruff lint, строгий mypy и pytest.
Отдельные команды: `make test`, `make format-check`, `make lint`, `make typecheck`.
Исправление форматирования и замечаний линтера: `make format`, `make lint-fix`.
Запуск бота: `make run`; сборка образа: `make docker-build`.

В PowerShell путь к виртуальному окружению можно передать явно:

```powershell
make PYTHON=.venv/Scripts/python.exe check
```

Без GNU Make проверки запускаются напрямую:

```sh
python -m ruff format --check .
python -m ruff check .
python -m mypy
python -m pytest -q
```

Тесты проверяют все 75 комбинаций, сброс выбора и продолжение после перезапуска.
Локальный HTTP-сервер задерживает ответы и проверяет, что запросы пересекаются
по времени и что следующий шаг одного пользователя ждёт предыдущий.

## Docker

Скопируйте `.env.example` в `.env` и задайте токен. В PowerShell используется
`Copy-Item .env.example .env`, в Linux / macOS — `cp .env.example .env`.

```sh
docker build -t unn-2026-fatekhov-pizza-async:local .
docker volume create pizza-async-orders
docker run --rm --env-file .env -e DB_PATH=/data/orders.sqlite3 -v pizza-async-orders:/data unn-2026-fatekhov-pizza-async:local
```

Именованный том `pizza-async-orders` сохраняет базу при удалении и повторном создании
контейнера. При следующем запуске укажите тот же том. Контейнер работает
от непривилегированного пользователя, каталог `/data` доступен ему для записи.
Секреты и файлы базы не включаются в Git и Docker-контекст.

Опубликованный образ:

```text
ghcr.io/kamil-fatekhov/unn-2026-fatekhov-pizza-async:latest
```

## CI

GitHub Actions проверяет форматирование, линтер, типы и тесты для pull request
в `master` и push в `master`. После проверок pull request собирает Docker-образ
без публикации и без прав записи пакетов. Push в `master` собирает и публикует
образ в GHCR с тегами `latest` и SHA коммита. Публикация использует `GITHUB_TOKEN`;
токен Telegram для CI не нужен.

Репозиторий: [unn-2026-fatekhov-pizza-async](https://github.com/Kamil-Fatekhov/unn-2026-fatekhov-pizza-async).
