
CREATE TABLE IF NOT EXISTS pq_items (
    id       TEXT PRIMARY KEY,
    priority DOUBLE PRECISION NOT NULL,
    value    JSONB,
    seq      BIGINT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_pq_items_priority ON pq_items (priority);
