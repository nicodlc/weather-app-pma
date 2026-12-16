CREATE TABLE IF NOT EXISTS locations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL,
    state text,
    country text NOT NULL,
    lat numeric(9,6) NOT NULL,
    long numeric(9,6) NOT NULL,
    timezone text NOT NULL,
    UNIQUE (lat, long)
);

CREATE TABLE IF NOT EXISTS queries (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    location_id uuid NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
    search_text text NOT NULL,
    _start_date date NOT NULL,
    _end_date date NOT NULL,
    interval_hours smallint NOT NULL DEFAULT 24 CHECK (interval_hours BETWEEN 1 AND 24),
    note text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (end_date >= start_date)
);

CREATE TABLE IF NOT EXISTS readings (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    query_id uuid NOT NULL REFERENCES queries(id) ON DELETE CASCADE,
    date_time timestamptz NOT NULL,
    temp_f numeric(5,1),
    feels_like_f numeric(5,1),
    humidity smallint,
    wind_speed_mph numeric(5,1),
    wind_dir text,
    weather text,
    UNIQUE (query_id, date_time)
);

CREATE INDEX IF NOT EXISTS idx_queries_location ON queries(location_id);
CREATE INDEX IF NOT EXISTS idx_queries_created ON queries(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_readings_query ON readings(query_id);
