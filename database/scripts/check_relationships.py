
from pathlib import Path
import duckdb


# Определяем пути к файлам проекта
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "raw" / "yambda_50m"

EVENTS = DATA / "flat" / "50m" / "multi_event.parquet"
ARTISTS = DATA / "artist_item_mapping.parquet"
ALBUMS = DATA / "album_item_mapping.parquet"

con = duckdb.connect()

# Проверяем пересечение треков между событиями и справочниками
queries = {
    "artist_overlap": f"""
        SELECT COUNT(DISTINCT a.item_id)
        FROM read_parquet('{ARTISTS}') a
        INNER JOIN (
            SELECT DISTINCT item_id
            FROM read_parquet('{EVENTS}')
        ) e ON a.item_id = e.item_id
    """,
    "album_overlap": f"""
        SELECT COUNT(DISTINCT a.item_id)
        FROM read_parquet('{ALBUMS}') a
        INNER JOIN (
            SELECT DISTINCT item_id
            FROM read_parquet('{EVENTS}')
        ) e ON a.item_id = e.item_id
    """,
    "unique_tracks_total": f"""
        SELECT COUNT(DISTINCT item_id)
        FROM (
            SELECT item_id FROM read_parquet('{EVENTS}')
            UNION
            SELECT item_id FROM read_parquet('{ARTISTS}')
            UNION
            SELECT item_id FROM read_parquet('{ALBUMS}')
        ) t
    """
}

print("ПРОВЕРКА СВЯЗЕЙ")

for name, query in queries.items():
    result = con.execute(query).fetchone()[0]
    print(f"{name}: {result:,}")

# Проверяем согласованность полей событий
query = f"""
    SELECT
        event_type,
        COUNT(*) AS total,
        COUNT(*) FILTER (
            WHERE event_type = 'listen'
              AND (
                  played_ratio_pct IS NULL
                  OR track_length_seconds IS NULL
              )
        ) AS invalid_listens,
        COUNT(*) FILTER (
            WHERE event_type <> 'listen'
              AND (
                  played_ratio_pct IS NOT NULL
                  OR track_length_seconds IS NOT NULL
              )
        ) AS unexpected_values
    FROM read_parquet('{EVENTS}')
    GROUP BY event_type
    ORDER BY event_type
"""

print("\nПРОВЕРКА ПОЛЕЙ СОБЫТИЙ")
print(con.execute(query).df().to_string(index=False))

con.close()
