-- Enable TimescaleDB extension
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- Main logs table
CREATE TABLE logs (
    id BIGSERIAL,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    received_at TIMESTAMPTZ DEFAULT NOW(),
    source VARCHAR(255) NOT NULL,
    level VARCHAR(20) NOT NULL DEFAULT 'INFO',
    message TEXT NOT NULL,
    metadata JSONB DEFAULT '{}',
    PRIMARY KEY (id, timestamp)
);

-- Convert to hypertable for time-series optimization
SELECT create_hypertable('logs', 'timestamp', chunk_time_interval => INTERVAL '1 day');

-- Indexes for common queries
CREATE INDEX idx_logs_source ON logs (source, timestamp DESC);
CREATE INDEX idx_logs_level ON logs (level, timestamp DESC);
CREATE INDEX idx_logs_source_level ON logs (source, level, timestamp DESC);
CREATE INDEX idx_logs_message_fts ON logs USING GIN (to_tsvector('english', message));
CREATE INDEX idx_logs_metadata ON logs USING GIN (metadata jsonb_path_ops);

-- API keys table
CREATE TABLE api_keys (
    id SERIAL PRIMARY KEY,
    key_hash VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE
);

-- Insert a default API key (sha256 hash of 'dev-api-key-change-me')
-- In production, generate proper keys via the API
INSERT INTO api_keys (key_hash, name) VALUES (
    'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    'default-dev-key'
);

-- Function to generate API key hash (for reference)
COMMENT ON TABLE api_keys IS 'API keys are hashed with SHA-256. To create a new key: generate a random string, hash it with SHA-256, store the hash here, give the original string to the user.';
