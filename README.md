# SIEM Log Management System

A lightweight, self-hosted log management system with PostgreSQL/TimescaleDB backend, REST API, and web interface.

## Quick Start

1. **Start the services:**
   ```bash
   docker compose up -d
   ```

2. **Wait for services to be healthy** (about 30 seconds)

3. **Access the web interface:**
   - Open http://localhost:3000
   - Default API key: `dev-api-key-change-me`

4. **API Documentation:**
   - Swagger UI: http://localhost:8000/docs
   - ReDoc: http://localhost:8000/redoc

## Ingesting Logs

### Single Log
```bash
curl -X POST http://localhost:8000/api/v1/logs \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-change-me" \
  -d '{
    "source": "my-app",
    "level": "INFO",
    "message": "Application started successfully",
    "metadata": {"version": "1.0.0"}
  }'
```

### Batch Logs
```bash
curl -X POST http://localhost:8000/api/v1/logs/batch \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-change-me" \
  -d '{
    "logs": [
      {"source": "web-server", "level": "INFO", "message": "Request received"},
      {"source": "web-server", "level": "ERROR", "message": "Database connection failed"}
    ]
  }'
```

## Querying Logs

### List Logs
```bash
curl -H "X-API-Key: dev-api-key-change-me" \
  "http://localhost:8000/api/v1/logs?level=ERROR&limit=10"
```

### Search Logs
```bash
curl -H "X-API-Key: dev-api-key-change-me" \
  "http://localhost:8000/api/v1/logs/search?q=database"
```

### Get Stats
```bash
curl -H "X-API-Key: dev-api-key-change-me" \
  "http://localhost:8000/api/v1/stats"
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/logs` | Ingest single log |
| POST | `/api/v1/logs/batch` | Ingest up to 1000 logs |
| GET | `/api/v1/logs` | List logs with filters |
| GET | `/api/v1/logs/search?q=` | Full-text search |
| GET | `/api/v1/logs/{id}` | Get single log |
| GET | `/api/v1/stats` | Get statistics |

## Query Parameters

- `source` - Filter by source
- `level` - Filter by level (DEBUG, INFO, WARN, ERROR, CRITICAL)
- `start_time` - Filter logs after this ISO timestamp
- `end_time` - Filter logs before this ISO timestamp
- `limit` - Number of results (default: 100, max: 1000)
- `offset` - Skip this many results

## Log Collectors

### Pi-hole DNS Logs

Collect DNS query logs from your Pi-hole:

```bash
# Install dependency
pip install requests

# Get your Pi-hole API token from:
# Pi-hole Admin > Settings > API > Show API token

# Run the collector
python collectors/pihole_collector.py \
  --pihole-url http://192.168.1.x \
  --api-token YOUR_PIHOLE_API_TOKEN \
  --interval 30
```

Options:
- `--interval` - Poll interval in seconds (default: 30)
- `--once` - Run once and exit
- `--siem-url` - SIEM API URL (default: http://localhost:8000)

The collector maps Pi-hole queries to log entries with metadata including domain, client IP, query type, and block status.

## Project Structure

```
/SIEM
  /api              # FastAPI backend
  /web              # React frontend
  /collectors       # Log collection scripts
  /db               # Database initialization
  docker-compose.yml
  .env
```

## Development

### Run API locally (outside Docker)
```bash
cd api
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Run Web locally (outside Docker)
```bash
cd web
npm install
npm run dev
```

## Configuration

Environment variables in `.env`:

| Variable | Description | Default |
|----------|-------------|---------|
| `DB_PASSWORD` | PostgreSQL password | `siem_secret_123` |
| `API_KEY_SALT` | Salt for hashing API keys | `change_this_salt_in_production` |
| `DEV_API_KEY` | Development API key | `dev-api-key-change-me` |

## Ports

| Service | Port |
|---------|------|
| Web UI | 3000 |
| API | 8000 |
| PostgreSQL | 5432 |
