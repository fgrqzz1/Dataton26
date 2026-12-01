from pathlib import Path
import os

import duckdb
import psycopg
from dotenv import load_dotenv


# Определяем пути проекта
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "raw" / "yambda_50m"

ARTISTS_FILE = DATA / "artist_item_mapping.parquet"
ALBUMS_FILE = DATA / "album_item_mapping.parquet"

# Загружаем настройки подключения
load_dotenv(ROOT / ".env")
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("Не найдена переменная DATABASE_URL в .env")

# Проверяем наличие файлов
for file in [ARTISTS_FILE, ALBUMS_FILE]:
    if not file.exists():
        raise FileNotFoundError(f"Файл не найден: {file}")

# Настраиваем DuckDB
TEMP_DIR = ROOT / "database" / "tmp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

duck = duckdb.connect()
duck.execute(f"SET temp_directory = '{TEMP_DIR.as_posix()}'")

# Описываем источники и целевые таблицы
sources = [
    {
        "name": "artist_item_mapping",
        "file": ARTISTS_FILE,
        "expected": 9_271_906,
        "columns": "artist_id, item_id"
    },
    {
        "name": "album_item_mapping",
        "file": ALBUMS_FILE,
        "expected": 9_651_644,
        "columns": "album_id, item_id"
    }
]

print("=" * 60)
print("ЗАГРУЗКА СВЯЗЕЙ YAMBDA")
print("=" * 60)

try:
    with psycopg.connect(DATABASE_URL) as conn:

        # Проверяем, что таблицы ещё пустые
        with conn.cursor() as cur:
            for source in sources:
                table = source["name"]

                cur.execute(f"SELECT COUNT(*) FROM core.{table}")
                count = cur.fetchone()[0]

                if count > 0:
                    raise RuntimeError(
                        f"Таблица {table} уже содержит {count:,} записей. "
                        "Повторную загрузку выполнять нельзя."
                    )

        # Загружаем каждую таблицу отдельно
        for source in sources:
            table = source["name"]
            file = source["file"]
            columns = source["columns"]
            expected = source["expected"]

            print(f"\nЗагрузка core.{table}...")

            query = f"""
                SELECT {columns}
                FROM read_parquet('{file.as_posix()}')
            """

            cursor = duck.execute(query)
            loaded = 0

            with conn.transaction():
                with conn.cursor() as cur:

                    while True:
                        rows = cursor.fetchmany(50_000)

                        if not rows:
                            break

                        with cur.copy(
                            f"COPY core.{table} ({columns}) FROM STDIN"
                        ) as copy:
                            for row in rows:
                                copy.write_row(row)

                        loaded += len(rows)
                        print(f"Загружено: {loaded:,} / {expected:,}")

            if loaded != expected:
                raise RuntimeError(
                    f"Количество записей не совпало: "
                    f"{loaded:,} вместо {expected:,}"
                )

            print(f"Таблица {table} успешно загружена.")

        # Итоговая проверка
        print("\n" + "=" * 60)
        print("ПРОВЕРКА ЗАГРУЗКИ")
        print("=" * 60)

        with conn.cursor() as cur:
            for source in sources:
                table = source["name"]

                cur.execute(f"SELECT COUNT(*) FROM core.{table}")
                count = cur.fetchone()[0]

                print(f"{table}: {count:,}")

    print("\nЗАГРУЗКА СВЯЗЕЙ ЗАВЕРШЕНА")

finally:
    duck.close()
