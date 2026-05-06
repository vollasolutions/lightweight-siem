# lightweight-siem — Punch List to v0.1

This is the working punch list for getting `lightweight-siem` from its current
alpha state to a tagged v0.1 release that makes it credibly "a SIEM" rather
than "a log API."

It's split into three tiers:
- **Must-have for v0.1** — these are the things that justify the name "SIEM"
- **Should-have for v0.1** — quality-of-life and credibility items
- **Nice-to-have / can defer to v0.2** — improvements that don't block release

Estimated total effort to v0.1: **20–30 hours of focused work**, spread over
4–8 weekends depending on cadence.

---

## Must-have for v0.1

These define whether the tool is actually a SIEM. Without these, the README's
claim of "the things a SIEM actually has to do — ingest, search, correlate,
alert" is half-true at best.

### 1. Detection rules engine — the core feature

**What:** A scheduled job that reads YAML rule definitions, runs them as
parameterized queries against the logs table, and creates `alerts` records
when rules match.

**Why it matters:** Right now the tool ingests and lets you search. That's
log management, not SIEM. The rules engine is what turns it into a SIEM.

**Concrete tasks:**
- [ ] Define a YAML rule schema. Start with something simple:
      ```yaml
      id: failed-login-burst
      name: "Failed login burst from single IP"
      severity: medium
      query: |
        SELECT source_ip, COUNT(*) AS attempts
        FROM logs
        WHERE level = 'WARN'
          AND message ILIKE '%failed login%'
          AND timestamp > NOW() - INTERVAL '5 minutes'
        GROUP BY source_ip
        HAVING COUNT(*) >= 10
      schedule: "*/1 * * * *"   # every minute
      ```
- [ ] Add a `rules/` directory at the repo root for rule files
- [ ] Write a rule loader that validates YAML against the schema on startup
- [ ] Add an `alerts` table to the database (rule_id, fired_at, payload, ack'd_at)
- [ ] Build a scheduled rule evaluator (APScheduler or similar — keep it
      in-process, no Celery)
- [ ] Add an alert query endpoint: `GET /api/v1/alerts`
- [ ] Ship 3–5 reference rules so people see how it works:
      - Failed login burst
      - 5xx error rate spike
      - New high-severity log source seen for the first time
      - Critical-level event
      - DNS to a known bad TLD (uses Pi-hole collector data)

**Effort:** ~8–12 hours. This is the meaty one.

**Acceptance test:** Send 15 fake "failed login" events from the same IP via
the ingest API. Within 60 seconds, the alerts endpoint returns one alert.

---

### 2. Alert delivery — make alerts leave the system

**What:** Webhook-based alert delivery. Slack-compatible payload format
because that covers ~80% of real-world use.

**Why it matters:** An alert nobody sees isn't an alert. This closes the loop
on what makes a SIEM useful.

**Concrete tasks:**
- [ ] Add a `notifications` config section to `.env` and config:
      ```
      WEBHOOK_URL=https://hooks.slack.com/services/...
      WEBHOOK_MIN_SEVERITY=medium
      ```
- [ ] Build a notification worker that polls the alerts table for un-sent
      alerts and posts them via webhook
- [ ] Format payloads as Slack-compatible JSON (works with Slack, Mattermost,
      Discord, generic webhook receivers)
- [ ] Add retry-with-backoff for failed deliveries
- [ ] Mark alerts as delivered to prevent double-firing
- [ ] Document setup with screenshots in `docs/ALERTS.md`

**Effort:** ~3–5 hours.

**Acceptance test:** Trigger the failed-login rule. A Slack message arrives
in the configured channel within 60 seconds.

---

### 3. Second collector — prove the pattern

**What:** A working Cloudflare collector that pulls firewall events or HTTP
request logs and forwards them to the ingest API.

**Why it matters:** One collector (Pi-hole) is a sample. Two collectors prove
the architecture is extensible. Cloudflare specifically is on-brand for the
project's target audience (small SaaS companies) and for your background.

**Concrete tasks:**
- [ ] Pick a Cloudflare API surface. Recommended: the "Firewall Events" API
      (`/zones/{zone_id}/firewall/events`) — it's straightforward and
      security-relevant.
- [ ] Write `collectors/cloudflare_collector.py` mirroring the structure of
      the Pi-hole collector
- [ ] Document required Cloudflare API token scopes
- [ ] Add a `--since` CLI flag for backfilling
- [ ] Map Cloudflare event fields to the SIEM log schema (action, ray_id,
      country, ip, hostname, rule_id, etc. into metadata)
- [ ] Update README and add `docs/COLLECTORS.md`

**Effort:** ~3–5 hours.

**Acceptance test:** Run the collector against a real Cloudflare zone (one
of your own domains works fine). Within 5 minutes, Cloudflare events appear
in the SIEM with proper field mapping.

---

### 4. Tag a v0.1 release

**What:** A GitHub release with release notes and a changelog.

**Why it matters:** "No releases published" reads as "this is half-finished."
A tag with notes signals "this works, here's what's in it."

**Concrete tasks:**
- [ ] Add a `CHANGELOG.md` following the [Keep a Changelog](https://keepachangelog.com/) format
- [ ] Tag `v0.1.0` once the must-haves above are merged to main
- [ ] Write release notes covering: what works, what's known to be missing,
      who this is for, what's coming next
- [ ] Pin a stable docker-compose image tag rather than `:latest`

**Effort:** ~1 hour.

---

## Should-have for v0.1

Not strictly necessary, but each of these meaningfully increases the
"this person ships polished work" signal. Do as many as you can without
delaying release.

### 5. README polish

- [ ] Add a screenshot of the web UI to the README
- [ ] Update GitHub repo description and topics

**Effort:** ~30 minutes.

### 6. Tests for the API layer

- [ ] Add `pytest` with `httpx.AsyncClient` for the FastAPI endpoints
- [ ] Cover the happy path of ingest, list, and search
- [ ] Cover one auth-failure case
- [ ] Wire up GitHub Actions to run tests on push/PR

**Effort:** ~3–4 hours. Tests aren't strictly required for v0.1, but a
green CI badge on the README is genuinely persuasive.

### 7. SETUP.md and COLLECTORS.md

- [ ] Move detailed setup out of the README into `docs/SETUP.md`
- [ ] Cover production hardening basics: change default API key, run behind
      TLS, restrict database port exposure, enable PostgreSQL backups
- [ ] Write `docs/COLLECTORS.md` explaining how to write a custom collector

**Effort:** ~2 hours.

### 8. Better default API key behavior

- [ ] On first startup, generate a random API key if `DEV_API_KEY` is unset
      and write it to `data/initial-api-key.txt`
- [ ] Log a clear warning if the default `dev-api-key-change-me` is in use
- [ ] Document the migration path to production keys

**Effort:** ~1 hour. Small but it removes the most embarrassing default.

---

## Defer to v0.2 or later

Tempting to do, but not what makes v0.1 credible. Save these.

- OIDC / SSO integration
- Per-user API keys with audit trail
- Retention policies
- Downsampling
- More than three collectors
- A "rules library" repository
- ML-based anomaly detection
- Multi-node clustering

---

## Honest dev-experience improvements

Things that won't show up in the README but will make working on this
project less painful:

- [ ] Add a `Makefile` with common commands (`make up`, `make logs`, `make test`, `make db-shell`)
- [ ] Add a `scripts/seed-fake-data.py` that pumps realistic-looking events
      into the system for demo and testing
- [ ] Add database migrations (Alembic) instead of init SQL — you'll
      regret hand-managed schemas the moment you change anything
- [ ] Pre-commit hooks for `ruff` + `black` so commits stay clean

---

## Suggested ordering

If you can do this in 4 weekends:

**Weekend 1:** Tasks 5 and 8 (README + API key behavior). Easy wins, fast
visible progress, low cognitive load. Plus most of task 1 — design the rule
schema and write the rule loader. Don't try to evaluate yet.

**Weekend 2:** Finish task 1 (rules engine) end-to-end. By end of weekend,
you should be able to fire a rule and see an alert in the database.

**Weekend 3:** Task 2 (alert delivery) and task 3 (Cloudflare collector).
These are independent, do them in whichever order feels fresher.

**Weekend 4:** Tests (task 6), docs (task 7), tag the release (task 4).

If life gets in the way, the minimum viable v0.1 is tasks 1, 2, 4. Tasks 3
and 5 are the next-most-important. Everything else is polish.

---

## What "done" looks like

- [ ] Someone can `docker compose up`, follow the README, and within 5 minutes
      have a working SIEM ingesting Pi-hole or Cloudflare logs
- [ ] At least one detection rule fires within minutes of relevant events
- [ ] The fired alert lands in Slack (or webhook of choice)
- [ ] The README answers: who is this for, what does it do, what doesn't it
      do, and how do I run it
- [ ] There's a v0.1.0 release tag with release notes
- [ ] At least one test runs in CI on every push

When all of those are true, this is a credible portfolio project for a
senior security engineer. Until then, it's promising-but-incomplete.

---

*Last updated: 2026-05-06*
