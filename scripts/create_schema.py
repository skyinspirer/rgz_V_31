# Раздел III. Задание 5. Создание таблиц сервисом migrate.
from app.database import engine
from app.models import Base

if __name__ == "__main__":
    # III.5. Создаём недостающие таблицы и индексы без удаления данных.
    Base.metadata.create_all(engine)
