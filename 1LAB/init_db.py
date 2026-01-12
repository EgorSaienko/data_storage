"""
Скрипт для ініціалізації бази даних.
Використання: python init_db.py
"""
import sys
from sqlalchemy import create_engine, text
from app.config import settings
from app.database import Base, engine
from app import models


def init_database():
    """Створити всі таблиці в базі даних"""
    print("Створення таблиць...")
    Base.metadata.create_all(bind=engine)
    print("Таблиці успішно створені!")
    
    # Перевірка підключення
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT COUNT(*) FROM travel_plans"))
            count = result.scalar()
            print(f"База даних готова. Поточна кількість планів: {count}")
    except Exception as e:
        print(f"Помилка при перевірці: {e}")


if __name__ == "__main__":
    try:
        init_database()
    except Exception as e:
        print(f"Помилка ініціалізації: {e}")
        sys.exit(1)


