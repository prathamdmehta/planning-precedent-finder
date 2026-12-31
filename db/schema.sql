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
    decision_norm   text NOT NULL,    -- our shared label for it, see cleaning.py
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
    decision        text NOT NULL,    -- exactly what was published
    PRIMARY KEY (application_id, decision)
);

-- Added for Dublin. ALTER, so that an existing database gets them too.
ALTER TABLE applications DROP CONSTRAINT IF EXISTS applications_decision_norm_check;
ALTER TABLE applications ADD COLUMN IF NOT EXISTS kind    text;  -- permission, more_time or other
ALTER TABLE applications ADD COLUMN IF NOT EXISTS outcome text;  -- what finally happened, after any appeal
ALTER TABLE appeals      ADD COLUMN IF NOT EXISTS effect  text;  -- what the appeal changed, see cleaning.py
DROP VIEW IF EXISTS application_outcomes;  -- replaced by the outcome column

-- The cases people can search: real permissions with a real answer.
-- Only since 2016, because some councils' data goes back to the 1990s, and those
-- decisions followed older planning rules.
CREATE OR REPLACE VIEW searchable AS
SELECT id, authority, app_number, description, address, outcome,
       received_date, decision_date, source_url, geom, search
FROM applications
WHERE kind = 'permission' AND outcome IN ('granted', 'refused', 'split')
  AND received_date >= DATE '2016-01-01';

-- Refused, then granted later at the same spot. Filled by second_tries.py.
CREATE TABLE IF NOT EXISTS second_tries (
    refused_id  bigint PRIMARY KEY REFERENCES applications (id) ON DELETE CASCADE,
    granted_id  bigint NOT NULL REFERENCES applications (id) ON DELETE CASCADE
);

-- The official papers of an appeal. Filled by load_reasons.py.
CREATE TABLE IF NOT EXISTS appeal_papers (
    application_id  bigint PRIMARY KEY REFERENCES applications (id) ON DELETE CASCADE,
    case_number     text NOT NULL,
    outcome         text,             -- from the signed order; null if it doesn't say
    scanned         boolean NOT NULL, -- the order was read from a picture
    new_plans       boolean NOT NULL, -- granted after changed plans were sent in
    order_url       text,
    report_url      text
);

-- Why a case was refused, in the official wording.
CREATE TABLE IF NOT EXISTS refusal_reasons (
    application_id  bigint NOT NULL REFERENCES appeal_papers (application_id) ON DELETE CASCADE,
    position        int NOT NULL,
    source          text NOT NULL,    -- council, final, change or allowed, see main.py
    reason          text NOT NULL,
    topics          text[] NOT NULL,  -- plain labels, see reasons.py
    PRIMARY KEY (application_id, position)
);
ALTER TABLE refusal_reasons DROP CONSTRAINT IF EXISTS refusal_reasons_source_check;
