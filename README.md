# lightweight-siem

> A self-hosted log management and detection platform for teams that need real
> security visibility without enterprise-tier pricing.

[![Status: Alpha](https://img.shields.io/badge/status-alpha-orange.svg)](https://github.com/vollasolutions/lightweight-siem)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

---

## Why this exists

After running and architecting SIEM platforms for fifteen-plus years across
federal, enterprise, and SaaS environments — including production Splunk
deployments at Fortune 500 scale — I kept running into the same pattern at
smaller companies:

- **The good SIEMs are priced for organizations with a security team and a
  six-figure tooling budget.** Splunk, Sentinel, Chronicle, Datadog Security
  — all excellent, all start at "we need to talk to procurement."
- **The free options assume you'll build it yourself.** Bare ELK, OpenSearch,
  Grafana Loki, Wazuh — capable, but each one assumes you're going to invest
  weeks of engineering time before you have meaningful detection.
- **Lots of small companies fall in the gap.** A 30-person SaaS doesn't have
  a security engineer, can't justify $80k/year on a SIEM, and doesn't have
  the cycles to build their own from raw components.

`lightweight-siem` is for that gap. Opinionated defaults, a small surface
area, and the things a SIEM actually has to do — ingest, search, correlate,
alert — without the things it doesn't need to do for a 30-person company.

This is not trying to compete with Splunk. It's trying to be the thing you
run when you're 5–100 people and you finally need to take logs seriously.

## Design philosophy

A few opinions baked in:

- **Time-series first.** Logs are time-series data. TimescaleDB (a Postgres
  extension) handles the workload natively without the operational weight of
  Elasticsearch. One database, well understood.
- **Boring stack.** FastAPI for the ingest API. Postgres for storage. React
  for the UI. Docker Compose for deployment. No bespoke clustering, no
  custom message bus. You can read the entire stack in an afternoon.
- **Collector-first, not agent-first.** Most small teams don't want to roll
  out an agent across every host. They want to point existing log sources
  (Cloudflare, AWS CloudTrail, Pi-hole, syslog) at an endpoint. Collectors
  are scripts that run wherever the logs already live.
- **Detection rules as code.** Alerting logic lives in YAML files, version-
  controlled with the rest of the project. No clicking through a UI to
  define a rule.
- **Honest about scope.** This is for environments generating up to a few
  hundred million events per day. If you're past that, you've outgrown the
  use case this is built for.

## What it does (and doesn't) do

### What it does

- Ingest structured log events via REST API (single + batch)
- Store events in TimescaleDB with automatic time-based partitioning
- Search and filter logs by source, level, time range, and full-text query
- Run scheduled detection rules and surface matches as alerts *(in progress)*
- Provide a web UI for searching, dashboarding, and alert review
- Ship with example collectors for common sources

### What it doesn't do

- Compete with enterprise-grade SIEMs at scale
- Replace a SOAR platform — alerts surface in the UI; integrations to
  Slack/PagerDuty/email are explicit and minimal
- Run distributed across multiple nodes — single-instance by design
- Provide UEBA, ML-based anomaly detection, or threat intelligence
  enrichment — out of scope for v1
- Handle PCI/HIPAA-grade compliance attestations — bring your own controls

## Current status

**This project is in alpha.** It is being built in the open as a learning
exercise and as a tool I plan to actually use for small-org consulting
engagements through Volla Solutions.

What works today:

- ✓ Single + batch log ingestion via authenticated REST API
- ✓ TimescaleDB-backed storage with hypertable partitioning
- ✓ List, filter, and full-text search endpoints
- ✓ Statistics endpoint for basic dashboard data
- ✓ Pi-hole DNS collector (reference implementation)
- ✓ Web UI for log exploration

What's coming next (see [Roadmap](#roadmap)):

- ⏳ Detection rules engine (YAML-defined, scheduled evaluation)
- ⏳ Second reference collector (Cloudflare logs or syslog)
- ⏳ Alert routing to webhook/Slack/email
- ⏳ Auth beyond shared API keys (OIDC integration)
- ⏳ Retention policies and downsampling

## Quick start

```bash
# Clone and configure
git clone https://github.com/vollasolutions/lightweight-siem.git
cd lightweight-siem
cp .env.example .env   # then edit .env and set a real DB_PASSWORD

# Start
docker compose up -d

# Wait ~30 seconds for services to be healthy
# Web UI:    http://localhost:3000
# API docs:  http://localhost:8000/docs
# Default API key: dev-api-key-change-me
```

Send a test log:

```bash
curl -X POST http://localhost:8000/api/v1/logs \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-api-key-change-me" \
  -d '{
    "source": "my-app",
    "level": "INFO",
    "message": "Application started successfully"
  }'
```

Search what you ingested:

```bash
curl -H "X-API-Key: dev-api-key-change-me" \
  "http://localhost:8000/api/v1/logs?level=INFO&limit=10"
```

For full setup details, including production deployment notes, see
[docs/SETUP.md](docs/SETUP.md). *(Coming with v0.1)*

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Log Sources                              │
│   Cloudflare → Pi-hole → Syslog → App Logs → AWS CloudTrail    │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Collectors (Python)                         │
│        Poll, transform, and forward to ingest API               │
└────────────────────────┬────────────────────────────────────────┘
                         │ HTTPS / API key
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                   FastAPI Ingest Layer                          │
│         Validation → Auth → Batch optimization                  │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│              TimescaleDB (PostgreSQL Extension)                 │
│      Hypertables → Time partitioning → Full-text search         │
└──────────────────┬──────────────────────┬───────────────────────┘
                   │                      │
                   ▼                      ▼
        ┌──────────────────┐   ┌─────────────────────┐
        │  Query API +     │   │  Detection Engine   │
        │  React Web UI    │   │  (YAML rules)       │
        └──────────────────┘   └───────────┬─────────┘
                                            │
                                            ▼
                                   ┌────────────────────┐
                                   │ Alerts → Webhook   │
                                   │ Slack → Email      │
                                   └────────────────────┘
```

## API reference

| Method | Endpoint                 | Description                       |
| :----- | :----------------------- | :-------------------------------- |
| POST   | `/api/v1/logs`           | Ingest a single log event         |
| POST   | `/api/v1/logs/batch`     | Ingest up to 1,000 events         |
| GET    | `/api/v1/logs`           | List logs with filters            |
| GET    | `/api/v1/logs/search?q=` | Full-text search                  |
| GET    | `/api/v1/logs/{id}`      | Retrieve a single event           |
| GET    | `/api/v1/stats`          | Aggregate statistics              |

Full Swagger documentation at `/docs` once running.

## Collectors

| Collector        | Status      | Notes                                |
| :--------------- | :---------- | :----------------------------------- |
| Pi-hole          | ✓ Working   | DNS query telemetry, reference impl  |
| Syslog           | ✓ Working   | RFC 3164/5424 over UDP               |
| Cloudflare       | ⏳ Planned  | HTTP requests, WAF events, bot logs  |
| AWS CloudTrail   | 🔮 Future   | Account activity                     |

Want to write a collector? See [docs/COLLECTORS.md](docs/COLLECTORS.md).
*(Coming with v0.1)*

## Roadmap

**v0.1 — "Actually a SIEM"** *(target: Q3 2026)*
- [ ] YAML-defined detection rules with scheduled evaluation
- [ ] Alert model + storage + read API
- [ ] Webhook alert delivery (Slack-compatible)
- [ ] Cloudflare collector
- [ ] First tagged release

**v0.2 — "Real auth"** *(target: Q4 2026)*
- [ ] OIDC integration (Auth0 / Okta / Google as IdP)
- [ ] Per-user API keys with audit trail
- [ ] Role-based access (read-only viewers, admins, ingest-only services)

**v0.3 — "Operationally honest"** *(target: H1 2027)*
- [ ] Retention policies (auto-drop old data)
- [ ] Downsampling for long-term trends
- [ ] Production deployment docs (TLS, secrets, backup)

## Contributing

This is currently a solo project. Issues and discussions are welcome — PRs
are appreciated but please open an issue first to make sure the direction
fits.

## License

MIT — see [LICENSE](LICENSE).

## About the author

Built by [Will Havlovick](https://www.linkedin.com/in/will-havlovick-3aaa30b9/),
a security engineer with 25+ years across federal, enterprise, and SaaS
environments. CISSP. Splunk Enterprise Certified Core Consultant. This
project draws on that operator experience to encode opinions that came
from running real SIEMs at real companies.

Find me at [github.com/vollasolutions](https://github.com/vollasolutions).
