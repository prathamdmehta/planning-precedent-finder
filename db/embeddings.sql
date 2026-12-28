-- Safe to run more than once. Run by embed.py.
CREATE EXTENSION IF NOT EXISTS vector;

-- Kept apart from applications: it is big, and it can be rebuilt at any time.
CREATE TABLE IF NOT EXISTS embeddings (
    application_id    bigint PRIMARY KEY REFERENCES applications (id) ON DELETE CASCADE,
    model             text NOT NULL,
    description_hash  text NOT NULL,   -- shows when a description has changed since
    vector            vector(384) NOT NULL
);
