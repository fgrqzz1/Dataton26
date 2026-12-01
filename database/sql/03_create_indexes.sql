-- Создание индексов после загрузки данных

CREATE INDEX IF NOT EXISTS idx_events_uid_timestamp
ON core.events (uid, timestamp);

CREATE INDEX IF NOT EXISTS idx_events_item_id
ON core.events (item_id);

CREATE INDEX IF NOT EXISTS idx_events_type_source
ON core.events (event_type, is_organic);

CREATE INDEX IF NOT EXISTS idx_artist_mapping_item
ON core.artist_item_mapping (item_id);

CREATE INDEX IF NOT EXISTS idx_album_mapping_item
ON core.album_item_mapping (item_id);

ANALYZE core.users;
ANALYZE core.tracks;
ANALYZE core.artists;
ANALYZE core.albums;
ANALYZE core.events;
ANALYZE core.artist_item_mapping;
ANALYZE core.album_item_mapping;
