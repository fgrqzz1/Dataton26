-- Создание основных таблиц Yambda

CREATE TABLE IF NOT EXISTS core.users (
    uid BIGINT PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS core.tracks (
    item_id BIGINT PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS core.artists (
    artist_id BIGINT PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS core.albums (
    album_id BIGINT PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS core.events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_row_number BIGINT UNIQUE,
    uid BIGINT NOT NULL REFERENCES core.users(uid),
    item_id BIGINT NOT NULL REFERENCES core.tracks(item_id),
    timestamp BIGINT NOT NULL,
    is_organic BOOLEAN NOT NULL,
    event_type VARCHAR(20) NOT NULL,
    played_ratio_pct INTEGER,
    track_length_seconds BIGINT,

    CONSTRAINT chk_event_type CHECK (
        event_type IN ('listen', 'like', 'dislike', 'unlike', 'undislike')
    ),

    CONSTRAINT chk_event_attributes CHECK (
        (event_type = 'listen'
            AND played_ratio_pct IS NOT NULL
            AND track_length_seconds IS NOT NULL)
        OR
        (event_type <> 'listen'
            AND played_ratio_pct IS NULL
            AND track_length_seconds IS NULL)
    ),

    CONSTRAINT chk_played_ratio CHECK (
        played_ratio_pct IS NULL OR played_ratio_pct >= 0
    ),

    CONSTRAINT chk_track_length CHECK (
        track_length_seconds IS NULL OR track_length_seconds > 0
    )
);

CREATE TABLE IF NOT EXISTS core.artist_item_mapping (
    artist_id BIGINT NOT NULL REFERENCES core.artists(artist_id),
    item_id BIGINT NOT NULL REFERENCES core.tracks(item_id),
    PRIMARY KEY (artist_id, item_id)
);

CREATE TABLE IF NOT EXISTS core.album_item_mapping (
    album_id BIGINT NOT NULL REFERENCES core.albums(album_id),
    item_id BIGINT NOT NULL REFERENCES core.tracks(item_id),
    PRIMARY KEY (album_id, item_id)
);
