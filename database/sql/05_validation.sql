-- Проверка количества записей

SELECT 'users' AS table_name, COUNT(*) AS rows_count FROM core.users
UNION ALL
SELECT 'tracks', COUNT(*) FROM core.tracks
UNION ALL
SELECT 'events', COUNT(*) FROM core.events
UNION ALL
SELECT 'artists', COUNT(*) FROM core.artists
UNION ALL
SELECT 'albums', COUNT(*) FROM core.albums
UNION ALL
SELECT 'artist_item_mapping', COUNT(*) FROM core.artist_item_mapping
UNION ALL
SELECT 'album_item_mapping', COUNT(*) FROM core.album_item_mapping;

-- Распределение событий
SELECT event_type, COUNT(*) AS events_count
FROM core.events
GROUP BY event_type
ORDER BY events_count DESC;

-- Проверка пропусков в обязательных полях
SELECT
    COUNT(*) FILTER (WHERE uid IS NULL) AS null_users,
    COUNT(*) FILTER (WHERE item_id IS NULL) AS null_tracks,
    COUNT(*) FILTER (WHERE timestamp IS NULL) AS null_timestamps,
    COUNT(*) FILTER (WHERE event_type IS NULL) AS null_event_types
FROM core.events;

-- Проверка заполнения полей прослушивания
SELECT
    COUNT(*) FILTER (
        WHERE event_type = 'listen'
        AND (played_ratio_pct IS NULL OR track_length_seconds IS NULL)
    ) AS invalid_listens,
    COUNT(*) FILTER (
        WHERE event_type <> 'listen'
        AND (played_ratio_pct IS NOT NULL OR track_length_seconds IS NOT NULL)
    ) AS unexpected_values
FROM core.events;

-- Проверка связей с пользователями
SELECT COUNT(*) AS missing_users
FROM core.events e
LEFT JOIN core.users u ON e.uid = u.uid
WHERE u.uid IS NULL;

-- Проверка связей с треками
SELECT COUNT(*) AS missing_tracks
FROM core.events e
LEFT JOIN core.tracks t ON e.item_id = t.item_id
WHERE t.item_id IS NULL;

-- Проверка связей исполнителей
SELECT COUNT(*) AS missing_artists
FROM core.artist_item_mapping m
LEFT JOIN core.artists a ON m.artist_id = a.artist_id
WHERE a.artist_id IS NULL;

-- Проверка связей альбомов
SELECT COUNT(*) AS missing_albums
FROM core.album_item_mapping m
LEFT JOIN core.albums a ON m.album_id = a.album_id
WHERE a.album_id IS NULL;
