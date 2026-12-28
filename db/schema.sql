-- Safe to run more than once.
CREATE EXTENSION IF NOT EXISTS postgis;

-- One row per planning application.
CREATE TABLE IF NOT EXISTS applications (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    authority       text NOT NULL,
    app_number      text NOT NULL,
    description     text NOT NULL,
    address         text,
    app_type        text,
    status          text,
    decision_raw    text,             -- exactly what the council published
    decision_norm   text NOT NULL CHECK (decision_norm IN
                      ('granted', 'refused', 'none', 'invalid', 'withdrawn', 'other')),
    floor_area      double precision,
    received_date   date,
    decision_date   date,
    source_url      text,
    -- Irish Transverse Mercator: its units are metres, so distances are metres.
    geom            geometry(Point, 2157) NOT NULL,
    -- Search index text. Postgres keeps it in step with the description.
    search          tsvector GENERATED ALWAYS AS
                      (to_tsvector('english', description)) STORED,
    -- App numbers are only unique within one council.
    UNIQUE (authority, app_number)
);

CREATE INDEX IF NOT EXISTS applications_geom_idx   ON applications USING gist (geom);
CREATE INDEX IF NOT EXISTS applications_search_idx ON applications USING gin (search);

-- An application can have several appeals, so they get their own table.
CREATE TABLE IF NOT EXISTS appeals (
    application_id  bigint NOT NULL REFERENCES applications (id) ON DELETE CASCADE,
    decision        text NOT NULL,
    PRIMARY KEY (application_id, decision)
);

-- What finally happened, after any appeal.
CREATE OR REPLACE VIEW application_outcomes AS
SELECT a.id AS application_id,
       CASE
           WHEN p.refused AND p.granted THEN 'unclear'
           WHEN p.refused               THEN 'refused'
           WHEN p.granted               THEN 'granted'
           ELSE a.decision_norm         -- no appeal, or it was withdrawn/dismissed
       END AS outcome
FROM applications a
LEFT JOIN (
    SELECT application_id,
           bool_or(decision = 'REFUSED')                    AS refused,
           bool_or(decision IN ('CONDITIONAL', 'MODIFIED')) AS granted
    FROM appeals
    GROUP BY application_id
) p ON p.application_id = a.id;
