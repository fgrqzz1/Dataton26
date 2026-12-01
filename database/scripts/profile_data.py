
from pathlib import Path
import duckdb


# Определяем расположение файлов проекта
PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "raw" / "yambda_50m"

FILES = {
    "multi_event": DATA_DIR / "flat" / "50m" / "multi_event.parquet",
    "artist_mapping": DATA_DIR / "artist_item_mapping.parquet",
    "album_mapping": DATA_DIR / "album_item_mapping.parquet",
}

# Создаём подключение DuckDB
# Данные читаются непосредственно из Parquet
con = duckdb.connect()


def check_events(path):
    print("\n" + "=" * 65)
    print("ПРОВЕРКА СОБЫТИЙ")
    print("=" * 65)

    # Проверяем количество записей и уникальных сущностей
    query = """
        SELECT
            COUNT(*) AS total_rows,
            COUNT(DISTINCT uid) AS unique_users,
            COUNT(DISTINCT item_id) AS unique_tracks,
            COUNT(DISTINCT event_type) AS event_types
        FROM read_parquet(?)
    """

    result = con.execute(query, [str(path)]).df()
    print("\nОсновные показатели:")
    print(result.to_string(index=False))

    # Проверяем количество пропусков
    query = """
        SELECT
            COUNT(*) FILTER (WHERE uid IS NULL) AS null_uid,
            COUNT(*) FILTER (WHERE timestamp IS NULL) AS null_timestamp,
            COUNT(*) FILTER (WHERE item_id IS NULL) AS null_item_id,
            COUNT(*) FILTER (WHERE is_organic IS NULL) AS null_is_organic,
            COUNT(*) FILTER (WHERE played_ratio_pct IS NULL) AS null_played_ratio,
            COUNT(*) FILTER (WHERE track_length_seconds IS NULL) AS null_track_length,
            COUNT(*) FILTER (WHERE event_type IS NULL) AS null_event_type
        FROM read_parquet(?)
    """

    print("\nКоличество пропусков:")
    print(con.execute(query, [str(path)]).df().to_string(index=False))

    # Проверяем распределение типов событий
    query = """
        SELECT
            event_type,
            COUNT(*) AS events_count
        FROM read_parquet(?)
        GROUP BY event_type
        ORDER BY events_count DESC
    """

    print("\nРаспределение событий:")
    print(con.execute(query, [str(path)]).df().to_string(index=False))

    # Проверяем значения признаков и числовые диапазоны
    query = """
        SELECT
            MIN(timestamp) AS min_timestamp,
            MAX(timestamp) AS max_timestamp,
            MIN(played_ratio_pct) AS min_played_ratio,
            MAX(played_ratio_pct) AS max_played_ratio,
            MIN(track_length_seconds) AS min_track_length,
            MAX(track_length_seconds) AS max_track_length,
            MIN(is_organic) AS min_is_organic,
            MAX(is_organic) AS max_is_organic
        FROM read_parquet(?)
    """

    print("\nДиапазоны значений:")
    print(con.execute(query, [str(path)]).df().to_string(index=False))


def check_mapping(name, path, entity_column):
    print("\n" + "=" * 65)
    print(f"ПРОВЕРКА: {name}")
    print("=" * 65)

    # Проверяем количество записей и уникальных идентификаторов
    query = f"""
        SELECT
            COUNT(*) AS total_rows,
            COUNT(DISTINCT {entity_column}) AS unique_entities,
            COUNT(DISTINCT item_id) AS unique_tracks
        FROM read_parquet(?)
    """

    print(con.execute(query, [str(path)]).df().to_string(index=False))

    # Проверяем пропуски
    query = f"""
        SELECT
            COUNT(*) FILTER (WHERE {entity_column} IS NULL) AS null_entity,
            COUNT(*) FILTER (WHERE item_id IS NULL) AS null_item_id
        FROM read_parquet(?)
    """

    print("\nКоличество пропусков:")
    print(con.execute(query, [str(path)]).df().to_string(index=False))

    # Проверяем повторяющиеся пары сущность-трек
    query = f"""
        SELECT
            COUNT(*) AS duplicate_pairs
        FROM (
            SELECT
                {entity_column},
                item_id
            FROM read_parquet(?)
            GROUP BY {entity_column}, item_id
            HAVING COUNT(*) > 1
        ) AS duplicates
    """

    print("\nПовторяющиеся пары:")
    print(con.execute(query, [str(path)]).df().to_string(index=False))


if __name__ == "__main__":

    print("ПРОФИЛИРОВАНИЕ YAMBDA-50M")

    check_events(FILES["multi_event"])

    check_mapping(
        "ARTIST MAPPING",
        FILES["artist_mapping"],
        "artist_id"
    )

    check_mapping(
        "ALBUM MAPPING",
        FILES["album_mapping"],
        "album_id"
    )

    print("\nПРОВЕРКА ЗАВЕРШЕНА")

    con.close()
