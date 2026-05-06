# SIEM Log Management System

A lightweight, self-hosted log management system built with TimescaleDB, FastAPI, and React.

## Quick Reference

```bash
# Start all services
docker compose up -d

# Stop all services
docker compose down

# View logs
docker compose logs -f api

# Rebuild after changes
docker compose build && docker compose up -d
```

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────────┐
│ Log Sources │────▶│  FastAPI    │────▶│  TimescaleDB    │
│ (collectors)│     │  (port 8000)│     │  (port 5432)    │
└─────────────┘     └──────┬──────┘     └─────────────────┘
                           │
                    ┌──────▼──────┐
                    │  React UI   │
                    │  (port 3000)│
                    └─────────────┘
```

## Project Structure

```
/SIEM
├── api/                    # FastAPI backend
│   └── app/
│       ├── main.py         # App entry point, CORS config
│       ├── config.py       # Settings (DATABASE_URL, API_KEY_SALT)
│       ├── auth.py         # API key validation
│       ├── db/database.py  # SQLAlchemy async session
│       ├── models/log.py   # Pydantic models
│       └── routers/logs.py # All API endpoints
├── web/                    # React frontend
│   └── src/
│       ├── App.tsx         # Main app with filters
│       ├── services/api.ts # API client
│       └── components/     # LogTable, Filters, Stats
├── collectors/             # Log collection scripts
│   └── pihole_collector.py # Pi-hole DNS log collector
├── db/
│   └── init.sql            # Schema, indexes, hypertable
├── docker-compose.yml
├── .env                    # Secrets (DB_PASSWORD, API_KEY_SALT)
└── README.md
```

## API Endpoints

All endpoints require `X-API-Key` header.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/v1/logs` | Ingest single log |
| `POST` | `/api/v1/logs/batch` | Ingest up to 1000 logs |
| `GET` | `/api/v1/logs` | List logs (supports `?source=`, `?level=`, `?limit=`, `?offset=`) |
| `GET` | `/api/v1/logs/search?q=` | Full-text search |
| `GET` | `/api/v1/logs/{id}` | Get single log |
| `GET` | `/api/v1/stats` | Aggregated statistics |
| `GET` | `/health` | Health check |

## Log Format

```json
{
  "timestamp": "2026-03-24T10:30:00Z",  // optional, defaults to now
  "source": "pihole",                    // required
  "level": "INFO",                       // DEBUG|INFO|WARN|ERROR|CRITICAL
  "message": "DNS query for example.com", // required
  "metadata": {                          // optional JSONB
    "domain": "example.com",
    "client": "192.168.1.50"
  }
}
```

## Database Schema

```sql
-- Main table (TimescaleDB hypertable)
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

-- Key indexes
idx_logs_source       -- (source, timestamp DESC)
idx_logs_level        -- (level, timestamp DESC)
idx_logs_message_fts  -- GIN full-text search
idx_logs_metadata     -- GIN JSONB containment
```

## Authentication

- Development: Use `X-API-Key: dev-api-key-change-me`
- Production: Generate keys, hash with SHA-256 + salt, store in `api_keys` table

## Adding New Log Sources

1. Create a collector script in `/collectors/`
2. Use the batch endpoint for efficiency:
   ```python
   requests.post(
       "http://localhost:8000/api/v1/logs/batch",
       headers={"X-API-Key": "dev-api-key-change-me"},
       json={"logs": [log1, log2, ...]}
   )
   ```
3. Map source data to the log format (timestamp, source, level, message, metadata)

## Running Collectors

### Pi-hole
```bash
python collectors/pihole_collector.py \
  --pihole-url http://192.168.1.x \
  --api-token YOUR_PIHOLE_API_TOKEN \
  --interval 30
```

## Common Tasks

### Query logs by level
```bash
curl -H "X-API-Key: dev-api-key-change-me" \
  "http://localhost:8000/api/v1/logs?level=ERROR&limit=50"
```

### Search logs
```bash
curl -H "X-API-Key: dev-api-key-change-me" \
  "http://localhost:8000/api/v1/logs/search?q=blocked"
```

### Filter by source and time
```bash
curl -H "X-API-Key: dev-api-key-change-me" \
  "http://localhost:8000/api/v1/logs?source=pihole&start_time=2026-03-24T00:00:00Z"
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DB_PASSWORD` | PostgreSQL password | `siem_secret_123` |
| `API_KEY_SALT` | Salt for hashing API keys | `change_this_salt_in_production` |
| `DEV_API_KEY` | Development API key | `dev-api-key-change-me` |
| `DATABASE_URL` | Full database connection string | Set in docker-compose |

## Ports

| Service | Port |
|---------|------|
| Web UI | 3000 |
| API | 8000 |
| PostgreSQL | 5432 |

## Troubleshooting

### API returns 401 Unauthorized
- Check `X-API-Key` header is set correctly
- Verify key matches `DEV_API_KEY` or is in `api_keys` table

### Database connection errors
- Ensure TimescaleDB is healthy: `docker compose ps`
- Check `DATABASE_URL` in docker-compose.yml

### Logs not appearing in UI
- Check browser console for errors
- Verify API proxy in nginx config
- Test API directly: `curl localhost:8000/api/v1/logs`
