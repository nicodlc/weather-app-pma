CREATE TABLE IF NOT EXISTS locations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL,
    state text,
    country text NOT NULL,
    lat numeric(9,6) NOT NULL,
    long numeric(9,6) NOT NULL,
    tz text NOT NULL,
    elev_m numeric,
    UNIQUE (lat, long)
);

CREATE TABLE IF NOT EXISTS queries (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    location_id uuid NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
    search_text text NOT NULL,
    start_date date NOT NULL,
    end_date date NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (end_date >= start_date)
);

CREATE TABLE IF NOT EXISTS forecast_periods (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    query_id uuid NOT NULL REFERENCES queries(id) ON DELETE CASCADE,
    date_time timestamptz NOT NULL,
    max_temp_c numeric(4,1),
    min_temp_c numeric(4,1),
    avg_temp_c numeric(4,1),
    avg_feelslike_c numeric(4,1),
    avg_dewpoint_c numeric(4,1),
    humidity smallint,
    pop smallint,
    precip_mm numeric(6,1),
    snow_cm numeric(6,1),
    pressure_mb numeric(6,1),
    wind_speed_kph numeric(5,1),
    wind_dir text,
    sky smallint,
    uvi numeric(3,1),
    visibility_km numeric(5,1),
    weather text,
    icon text,
    sunrise timestamptz,
    sunset timestamptz,
    UNIQUE (query_id, date_time)
);

CREATE INDEX IF NOT EXISTS idx_queries_location ON queries(location_id);
CREATE INDEX IF NOT EXISTS idx_periods_query ON forecast_periods(query_id);
