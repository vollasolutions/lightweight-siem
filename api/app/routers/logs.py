import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.models.log import LogCreate, LogResponse, LogBatchCreate, LogStats
from app.auth import get_api_key, verify_api_key

router = APIRouter(prefix="/api/v1", tags=["logs"])


async def validate_api_key(
    db: AsyncSession = Depends(get_db),
    api_key: str = Depends(get_api_key)
) -> str:
    if not await verify_api_key(db, api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive API key"
        )
    return api_key


@router.post("/logs", response_model=LogResponse, status_code=status.HTTP_201_CREATED)
async def create_log(
    log: LogCreate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(validate_api_key)
):
    """Ingest a single log entry."""
    timestamp = log.timestamp or datetime.now(timezone.utc)

    result = await db.execute(
        text("""
            INSERT INTO logs (timestamp, source, level, message, metadata)
            VALUES (:timestamp, :source, :level, :message, CAST(:metadata AS jsonb))
            RETURNING id, timestamp, received_at, source, level, message, metadata
        """),
        {
            "timestamp": timestamp,
            "source": log.source,
            "level": log.level.upper(),
            "message": log.message,
            "metadata": json.dumps(log.metadata)
        }
    )
    await db.commit()
    row = result.fetchone()

    return LogResponse(
        id=row.id,
        timestamp=row.timestamp,
        received_at=row.received_at,
        source=row.source,
        level=row.level,
        message=row.message,
        metadata=row.metadata
    )


@router.post("/logs/batch", status_code=status.HTTP_201_CREATED)
async def create_logs_batch(
    batch: LogBatchCreate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(validate_api_key)
):
    """Ingest multiple log entries (up to 1000)."""
    now = datetime.now(timezone.utc)

    for log in batch.logs:
        await db.execute(
            text("""
                INSERT INTO logs (timestamp, source, level, message, metadata)
                VALUES (:timestamp, :source, :level, :message, CAST(:metadata AS jsonb))
            """),
            {
                "timestamp": log.timestamp or now,
                "source": log.source,
                "level": log.level.upper(),
                "message": log.message,
                "metadata": json.dumps(log.metadata)
            }
        )
    await db.commit()

    return {"inserted": len(batch.logs)}


@router.get("/logs", response_model=list[LogResponse])
async def get_logs(
    db: AsyncSession = Depends(get_db),
    _: str = Depends(validate_api_key),
    source: str | None = Query(None, description="Filter by source"),
    level: str | None = Query(None, description="Filter by level (DEBUG, INFO, WARN, ERROR, CRITICAL)"),
    start_time: datetime | None = Query(None, description="Filter logs after this time"),
    end_time: datetime | None = Query(None, description="Filter logs before this time"),
    limit: int = Query(100, ge=1, le=1000, description="Number of logs to return"),
    offset: int = Query(0, ge=0, description="Number of logs to skip")
):
    """List logs with optional filters."""
    conditions = ["1=1"]
    params = {"limit": limit, "offset": offset}

    if source:
        conditions.append("source = :source")
        params["source"] = source
    if level:
        conditions.append("level = :level")
        params["level"] = level.upper()
    if start_time:
        conditions.append("timestamp >= :start_time")
        params["start_time"] = start_time
    if end_time:
        conditions.append("timestamp <= :end_time")
        params["end_time"] = end_time

    where_clause = " AND ".join(conditions)

    result = await db.execute(
        text(f"""
            SELECT id, timestamp, received_at, source, level, message, metadata
            FROM logs
            WHERE {where_clause}
            ORDER BY timestamp DESC
            LIMIT :limit OFFSET :offset
        """),
        params
    )

    rows = result.fetchall()
    return [
        LogResponse(
            id=row.id,
            timestamp=row.timestamp,
            received_at=row.received_at,
            source=row.source,
            level=row.level,
            message=row.message,
            metadata=row.metadata
        )
        for row in rows
    ]


@router.get("/logs/search", response_model=list[LogResponse])
async def search_logs(
    db: AsyncSession = Depends(get_db),
    _: str = Depends(validate_api_key),
    q: str = Query(..., min_length=1, description="Search query"),
    source: str | None = Query(None, description="Filter by source"),
    level: str | None = Query(None, description="Filter by level"),
    start_time: datetime | None = Query(None, description="Filter logs after this time"),
    end_time: datetime | None = Query(None, description="Filter logs before this time"),
    limit: int = Query(100, ge=1, le=1000, description="Number of logs to return"),
    offset: int = Query(0, ge=0, description="Number of logs to skip")
):
    """Full-text search logs."""
    conditions = ["to_tsvector('english', message) @@ plainto_tsquery('english', :query)"]
    params = {"query": q, "limit": limit, "offset": offset}

    if source:
        conditions.append("source = :source")
        params["source"] = source
    if level:
        conditions.append("level = :level")
        params["level"] = level.upper()
    if start_time:
        conditions.append("timestamp >= :start_time")
        params["start_time"] = start_time
    if end_time:
        conditions.append("timestamp <= :end_time")
        params["end_time"] = end_time

    where_clause = " AND ".join(conditions)

    result = await db.execute(
        text(f"""
            SELECT id, timestamp, received_at, source, level, message, metadata,
                   ts_rank(to_tsvector('english', message), plainto_tsquery('english', :query)) AS rank
            FROM logs
            WHERE {where_clause}
            ORDER BY rank DESC, timestamp DESC
            LIMIT :limit OFFSET :offset
        """),
        params
    )

    rows = result.fetchall()
    return [
        LogResponse(
            id=row.id,
            timestamp=row.timestamp,
            received_at=row.received_at,
            source=row.source,
            level=row.level,
            message=row.message,
            metadata=row.metadata
        )
        for row in rows
    ]


@router.get("/logs/{log_id}", response_model=LogResponse)
async def get_log(
    log_id: int,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(validate_api_key)
):
    """Get a single log by ID."""
    result = await db.execute(
        text("""
            SELECT id, timestamp, received_at, source, level, message, metadata
            FROM logs
            WHERE id = :id
        """),
        {"id": log_id}
    )

    row = result.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Log not found")

    return LogResponse(
        id=row.id,
        timestamp=row.timestamp,
        received_at=row.received_at,
        source=row.source,
        level=row.level,
        message=row.message,
        metadata=row.metadata
    )


@router.get("/stats", response_model=LogStats)
async def get_stats(
    db: AsyncSession = Depends(get_db),
    _: str = Depends(validate_api_key)
):
    """Get log statistics."""
    # Total count
    total_result = await db.execute(text("SELECT COUNT(*) FROM logs"))
    total = total_result.scalar()

    # By level
    level_result = await db.execute(
        text("SELECT level, COUNT(*) as count FROM logs GROUP BY level ORDER BY count DESC")
    )
    by_level = {row.level: row.count for row in level_result.fetchall()}

    # By source (top 10)
    source_result = await db.execute(
        text("SELECT source, COUNT(*) as count FROM logs GROUP BY source ORDER BY count DESC LIMIT 10")
    )
    by_source = {row.source: row.count for row in source_result.fetchall()}

    # Time range
    time_result = await db.execute(
        text("SELECT MIN(timestamp) as min_time, MAX(timestamp) as max_time FROM logs")
    )
    time_row = time_result.fetchone()

    return LogStats(
        total_logs=total or 0,
        by_level=by_level,
        by_source=by_source,
        time_range={
            "earliest": time_row.min_time if time_row else None,
            "latest": time_row.max_time if time_row else None
        }
    )
