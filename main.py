import asyncio
import logging
import sys
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from typing import Callable, Dict, Any, Awaitable

from bot.config import load_config
from bot.database.models import Base
from bot.handlers import user_router, admin_router


logging.basicConfig(level=logging.INFO)


class DatabaseMiddleware(BaseMiddleware):
    def __init__(self, session_pool):
        super().__init__()
        self.session_pool = session_pool

    async def __call__(
            self,
            handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
            event: TelegramObject,
            data: Dict[str, Any]
    ) -> Any:
        session = self.session_pool()
        data['session'] = session
        try:
            result = await handler(event, data)
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
        return result


async def main():
    # Загрузка конфигурации
    config = load_config()

    # Проверка обязательных переменных
    if not config.tg_bot.token:
        logging.error("BOT_TOKEN не задан в .env файле")
        sys.exit(1)

    if not config.tg_bot.admin_id:
        logging.error("ADMIN_ID не задан в .env файле")
        sys.exit(1)

    logging.info(f"Бот запускается для админа: {config.tg_bot.admin_id}")

    # Настройка базы данных
    database_url = f"sqlite:///{config.db.database}"
    engine = create_engine(database_url, echo=False)


    logging.getLogger('sqlalchemy.engine.Engine').setLevel(logging.WARNING)

    # Создание таблиц
    Base.metadata.create_all(engine)

    # Создание пула сессий
    session_pool = sessionmaker(engine, expire_on_commit=False)

    # Создание бота и диспетчера
    bot = Bot(token=config.tg_bot.token)
    dp = Dispatcher(storage=MemoryStorage())

    # Добавляем middleware для работы с БД
    dp.update.outer_middleware(DatabaseMiddleware(session_pool))

    # Регистрация роутеров
    dp.include_router(user_router)
    dp.include_router(admin_router)

    # Запуск поллинга
    try:
        await dp.start_polling(bot, config=config)
    except Exception as e:
        logging.error(f"Ошибка при запуске бота: {e}")
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())