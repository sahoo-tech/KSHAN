"""Durable transactional outbox background worker with crash-lease recovery, backoff, and DLQ."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Dict

from sqlalchemy import select

from app.core.database import get_session_factory
from app.core.logging import get_logger
from app.workers.models import OutboxEvent, OutboxStatus

logger = get_logger("kshan.outbox_worker")


async def _handle_event(ev: OutboxEvent) -> None:
    if ev.event_type == "receipt.generate":
        logger.info("outbox_receipt_generated", aggregate_id=ev.aggregate_id, shop_id=str(ev.shop_id))
    elif ev.event_type == "logistics.order_create":
        logger.info("outbox_logistics_ready", aggregate_id=ev.aggregate_id, shop_id=str(ev.shop_id))
    elif ev.event_type == "test.always_fail":
        raise RuntimeError("Simulated permanent handler failure for dead-letter verification.")
    else:
        logger.info("outbox_event_handled", event_type=ev.event_type, aggregate_id=ev.aggregate_id)


async def recover_stuck_outbox_events(lease_seconds: int = 60) -> int:
    """Reclaim PROCESSING events whose worker crashed before completing."""
    factory = get_session_factory()
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=lease_seconds)
    recovered = 0
    async with factory() as db:
        stuck = list(
            (
                await db.execute(
                    select(OutboxEvent)
                    .where(
                        OutboxEvent.status == OutboxStatus.PROCESSING,
                        OutboxEvent.processing_started_at.is_not(None),
                        OutboxEvent.processing_started_at < cutoff,
                    )
                    .with_for_update()
                )
            )
            .scalars()
            .all()
        )
        for ev in stuck:
            ev.processing_started_at = None
            ev.last_error = "Reclaimed after worker lease expiration (possible process crash)."
            if ev.attempts >= ev.max_attempts:
                ev.status = OutboxStatus.DEAD_LETTER
            else:
                ev.status = OutboxStatus.FAILED
                ev.next_retry_at = datetime.now(timezone.utc)
            recovered += 1
        await db.commit()
    return recovered


async def process_outbox_batch(batch_size: int = 20, lease_seconds: int = 60) -> Dict[str, int]:
    """Process due outbox events once after reclaiming expired leases; returns summary counts."""
    reclaimed = await recover_stuck_outbox_events(lease_seconds=lease_seconds)
    factory = get_session_factory()
    now = datetime.now(timezone.utc)
    counts = {"reclaimed": reclaimed, "processed": 0, "succeeded": 0, "retried": 0, "dead_lettered": 0}

    async with factory() as db:
        stmt = (
            select(OutboxEvent)
            .where(
                OutboxEvent.status.in_([OutboxStatus.PENDING, OutboxStatus.FAILED]),
                OutboxEvent.next_retry_at <= now,
            )
            .order_by(OutboxEvent.created_at.asc())
            .limit(batch_size)
            .with_for_update()
        )
        events = list((await db.execute(stmt)).scalars().all())
        for ev in events:
            counts["processed"] += 1
            ev.status = OutboxStatus.PROCESSING
            ev.processing_started_at = datetime.now(timezone.utc)
            ev.attempts += 1
            try:
                await _handle_event(ev)
                ev.status = OutboxStatus.SUCCEEDED
                ev.processed_at = datetime.now(timezone.utc)
                ev.processing_started_at = None
                ev.last_error = None
                counts["succeeded"] += 1
            except Exception as exc:
                ev.processing_started_at = None
                ev.last_error = str(exc)
                if ev.attempts >= ev.max_attempts:
                    ev.status = OutboxStatus.DEAD_LETTER
                    counts["dead_lettered"] += 1
                    logger.error("outbox_dead_letter", event_id=str(ev.id), event_type=ev.event_type, error=str(exc))
                else:
                    ev.status = OutboxStatus.FAILED
                    backoff_sec = min(300, 2 ** ev.attempts)
                    ev.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=backoff_sec)
                    counts["retried"] += 1
        await db.commit()
    return counts


async def run_worker_forever(poll_interval: float = 2.0) -> None:
    logger.info("outbox_worker_started", poll_interval=poll_interval)
    while True:
        try:
            await process_outbox_batch()
        except Exception as exc:
            logger.error("outbox_worker_loop_error", error=str(exc))
        await asyncio.sleep(poll_interval)


if __name__ == "__main__":
    asyncio.run(run_worker_forever())
