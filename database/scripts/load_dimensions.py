from pathlib import Path
import psycopg
import duckdb
from dotenv import load_dotenv
import os


# Определяем пути проекта
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "raw" / "yambda_50m"

EVENTS = DATA / "flat" / "50m" / "multi_event.parquet"
ARTISTS = DATA / "artist_item_mapping.parquet"
ALBUMS = DATA / "album_item_mapping.parquet"

# Загружаем настройки подключения
load_dotenv(ROOT / ".env")
DATABASE_URL = os.getenv("NEON_DATABASE_URL")

# Для локальной Docker PostgreSQL используем отдельную настройку
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://yambda:CHANGE_THIS_PASSWORD@localhost:5433/yambda_db"
)

if not DATABASE_URL:
    raise ValueError("Не найдена строка подключения к PostgreSQL")

# Проверяем наличие исходных файлов
for file in [EVENTS, ARTISTS, ALBUMS]:
    if not file.exists():
        raise FileNotFoundError(f"Файл не найден: {file}")

# Создаём временную директорию DuckDB
TEMP_DIR = ROOT / "database" / "tmp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

duck = duckdb.connect()
duck.execute(f"SET temp_directory = '{TEMP_DIR.as_posix()}'")

# Подготавливаем запросы для получения уникальных значений
queries = {
    "users": f"""
        SELECT DISTINCT uid
        FROM read_parquet('{EVENTS}')
        ORDER BY uid
    """,

    "tracks": f"""
        SELECT item_id
        FROM (
            SELECT item_id FROM read_parquet('{EVENTS}')
            UNION
            SELECT item_id FROM read_parquet('{ARTISTS}')
            UNION
            SELECT item_id FROM read_parquet('{ALBUMS}')
        ) AS all_tracks
        ORDER BY item_id
    """,

    "artists": f"""
        SELECT DISTINCT artist_id
        FROM read_parquet('{ARTISTS}')
        ORDER BY artist_id
    """,

    "albums": f"""
        SELECT DISTINCT album_id
        FROM read_parquet('{ALBUMS}')
        ORDER BY album_id
    """
}

# Соответствие таблиц и их первичных ключей
columns = {
    "users": "uid",
    "tracks": "item_id",
    "artists": "artist_id",
    "albums": "album_id"
}

print("=" * 60)
print("ЗАГРУЗКА СПРАВОЧНИКОВ YAMBDA")
print("=" * 60)

try:
    with psycopg.connect(DATABASE_URL) as conn:

        # Проверяем, что справочники ещё пустые
        with conn.cursor() as cur:
            for table in columns:
                cur.execute(f"SELECT COUNT(*) FROM core.{table}")
                count = cur.fetchone()[0]

                if count > 0:
                    raise RuntimeError(
                        f"Таблица core.{table} уже содержит {count:,} записей. "
                        "Повторную загрузку без очистки выполнять нельзя."
                    )

        # Загружаем справочники по очереди
        for table, query in queries.items():

            print(f"\nЗагрузка core.{table}...")

            cursor = duck.execute(query)
            loaded = 0

            with conn.cursor() as cur:

                while True:
                    rows = cursor.fetchmany(50_000)

                    if not rows:
                        break

                    with cur.copy(
                        f"COPY core.{table} ({columns[table]}) FROM STDIN"
                    ) as copy:

                        for row in rows:
                            copy.write_row(row)

                    loaded += len(rows)
                    print(f"Загружено: {loaded:,}")

            print(f"Таблица {table}: {loaded:,} записей")

        # Проверяем итоговое количество записей
        print("\n" + "=" * 60)
        print("ПРОВЕРКА ЗАГРУЗКИ")
        print("=" * 60)

        with conn.cursor() as cur:
            for table in columns:
                cur.execute(f"SELECT COUNT(*) FROM core.{table}")
                count = cur.fetchone()[0]
                print(f"{table}: {count:,}")

    print("\nЗАГРУЗКА СПРАВОЧНИКОВ ЗАВЕРШЕНА")

finally:
    duck.close()
