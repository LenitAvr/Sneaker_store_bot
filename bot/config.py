import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass
class DatabaseConfig:
    database: str

@dataclass
class TgBot:
    token: str
    admin_id: int

@dataclass
class Config:
    tg_bot: TgBot
    db: DatabaseConfig

def load_config() -> Config:
    # Загрузка конфигурации из переменных окружения
    return Config(
        tg_bot=TgBot(
            token=os.getenv('BOT_TOKEN', ''),
            admin_id=int(os.getenv('ADMIN_ID', 0))
        ),
        db=DatabaseConfig(
            database=os.getenv('DATABASE', 'shop.db')
        )
    )