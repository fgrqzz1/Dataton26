-- Аналитические представления

CREATE OR REPLACE VIEW analytics.event_summary AS
SELECT
    event_type,
    is_organic,
    COUNT(*) AS events_count,
    COUNT(DISTINCT uid) AS unique_users,
    COUNT(DISTINCT item_id) AS unique_tracks
FROM core.events
GROUP BY event_type, is_organic;

CREATE OR REPLACE VIEW analytics.user_activity AS
SELECT
    uid,
    COUNT(*) AS total_events,
    COUNT(*) FILTER (WHERE event_type = 'listen') AS listens,
    COUNT(*) FILTER (WHERE event_type = 'like') AS likes,
    COUNT(*) FILTER (WHERE event_type = 'dislike') AS dislikes,
    COUNT(DISTINCT item_id) AS unique_tracks
FROM core.events
GROUP BY uid;

CREATE OR REPLACE VIEW analytics.listening_statistics AS
SELECT
    is_organic,
    COUNT(*) AS total_listens,
    COUNT(DISTINCT uid) AS unique_users,
    COUNT(DISTINCT item_id) AS unique_tracks,
    ROUND(AVG(played_ratio_pct), 2) AS avg_played_ratio,
    ROUND(AVG(track_length_seconds), 2) AS avg_track_length
FROM core.events
WHERE event_type = 'listen'
GROUP BY is_organic;
