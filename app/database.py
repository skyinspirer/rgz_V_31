# Раздел III. Задание 1. Подключение к PostgreSQL 16.
import os

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


# III.1. Пароль берём из окружения, адрес БД зависит от способа запуска.
url = URL.create(
    "postgresql+psycopg",
    username="postgres",
    password=os.environ["POSTGRES_PASSWORD"],
    host=os.getenv("POSTGRES_HOST", "localhost"),
    database="furniture",
)
engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 4})
Session = sessionmaker(engine, expire_on_commit=False)


# III.1. Закрываем сессию после обработки запроса.
def get_db():
    with Session() as db:
        yield db
