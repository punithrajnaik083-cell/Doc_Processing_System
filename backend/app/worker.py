"""Background worker processing queued documents using ThreadPoolExecutor."""
import logging
import signal
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.pipeline.runner import process_document
from app.storage_cleanup import cleanup_orphaned_storage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("worker")

_stop_requested = False


def _signal_handler(sig, frame):
    global _stop_requested
    logger.info("Shutdown requested (Ctrl+C). Finishing in-flight jobs...")
    _stop_requested = True


signal.signal(signal.SIGINT, _signal_handler)
signal.signal(signal.SIGTERM, _signal_handler)


def update_heartbeat():
    """Update worker_heartbeat table beat_at timestamp."""
    if SessionLocal is None:
        return
    db: Session = SessionLocal()
    try:
        db.execute(
            text(
                "INSERT INTO worker_heartbeat (id, beat_at) VALUES (1, now()) "
                "ON CONFLICT (id) DO UPDATE SET beat_at = now();"
            )
        )
        db.commit()
    except Exception as e:
        logger.error(f"Failed to update worker heartbeat: {e}")
    finally:
        db.close()


def recover_stale_documents():
    """
    Check for documents stuck in 'processing' for more than 10 minutes.
    If attempts < 3 -> reset to 'queued'.
    Else -> mark 'failed' with system timeout message.
    """
    if SessionLocal is None:
        return
    db: Session = SessionLocal()
    try:
        # 1. Failed timed-out documents (attempts >= 3)
        res_fail = db.execute(
            text(
                """
                UPDATE documents
                SET status = 'failed',
                    failure_stage = 'system',
                    failure_reason = 'Processing timed out three times. Try a clearer or smaller file.',
                    updated_at = now()
                WHERE status = 'processing'
                  AND claimed_at < now() - INTERVAL '10 minutes'
                  AND attempts >= 3
                RETURNING id;
                """
            )
        )
        failed_ids = res_fail.fetchall()
        for row in failed_ids:
            logger.warning(f"Document {row[0]} failed after 3 timeouts.")

        # 2. Re-queued documents (attempts < 3)
        res_requeue = db.execute(
            text(
                """
                UPDATE documents
                SET status = 'queued',
                    claimed_at = NULL,
                    updated_at = now()
                WHERE status = 'processing'
                  AND claimed_at < now() - INTERVAL '10 minutes'
                  AND attempts < 3
                RETURNING id;
                """
            )
        )
        requeued_ids = res_requeue.fetchall()
        for row in requeued_ids:
            logger.info(f"Re-queued stale document {row[0]} for retry.")

        db.commit()
    except Exception as e:
        logger.error(f"Error recovering stale documents: {e}")
    finally:
        db.close()


def claim_queued_documents(limit: int) -> list[str]:
    """Atomically claim queued documents using SELECT ... FOR UPDATE SKIP LOCKED."""
    if SessionLocal is None:
        return []
    db: Session = SessionLocal()
    try:
        stmt = text(
            """
            UPDATE documents
            SET status = 'processing',
                claimed_at = now(),
                attempts = attempts + 1,
                updated_at = now()
            WHERE id IN (
                SELECT id FROM documents
                WHERE status = 'queued'
                ORDER BY created_at
                LIMIT :n
                FOR UPDATE SKIP LOCKED
            )
            RETURNING id;
            """
        )
        result = db.execute(stmt, {"n": limit})
        claimed = [str(row[0]) for row in result.fetchall()]
        db.commit()
        return claimed
    except Exception as e:
        logger.error(f"Error claiming documents: {e}")
        return []
    finally:
        db.close()


def run_single_job(doc_id_str: str):
    """Worker task processing a claimed document."""
    t0 = time.perf_counter()
    try:
        from uuid import UUID
        doc_uuid = UUID(doc_id_str)
        process_document(doc_uuid)

        # Log completion status
        if SessionLocal:
            db = SessionLocal()
            try:
                from app.models import Document
                doc = db.query(Document).filter(Document.id == doc_uuid).first()
                if doc:
                    dur = int((time.perf_counter() - t0) * 1000)
                    events = [f"{e.stage}: {e.duration_ms}ms" for e in (doc.processing_events or []) if e.duration_ms]
                    events_str = ", ".join(events) if events else "none"
                    logger.info(f"Document {doc.id} | final status: {doc.status} | total: {dur}ms | stages: [{events_str}]")
            finally:
                db.close()

    except Exception as e:
        logger.error(f"Worker task error for document {doc_id_str}: {e}", exc_info=True)


def main():
    logger.info(f"Starting Document Processing Worker (concurrency: {settings.WORKER_CONCURRENCY})...")
    last_heartbeat = 0.0
    last_recovery = 0.0
    last_cleanup = 0.0

    executor = ThreadPoolExecutor(max_workers=settings.WORKER_CONCURRENCY)

    try:
        while not _stop_requested:
            now = time.time()

            # Heartbeat every 30 seconds
            if now - last_heartbeat >= 30:
                update_heartbeat()
                last_heartbeat = now
            # Storage cleanup every 24 hours
            if now - last_cleanup >= 86400:
                try:
                    cleanup_orphaned_storage(dry_run=False, grace_days=7)
                except Exception:
                    logger.exception("Daily storage cleanup failed.")
                last_cleanup = now

            # Stale document recovery every 60 seconds
            if now - last_recovery >= 60:
                recover_stale_documents()
                last_recovery = now

            # Claim jobs
            claimed_ids = claim_queued_documents(settings.WORKER_CONCURRENCY)

            if claimed_ids:
                logger.info(f"Claimed {len(claimed_ids)} document(s): {', '.join(claimed_ids)}")
                futures = [executor.submit(run_single_job, doc_id) for doc_id in claimed_ids]
                for f in as_completed(futures):
                    # exceptions logged inside run_single_job
                    pass
            else:
                time.sleep(2)

    finally:
        logger.info("Shutting down ThreadPoolExecutor...")
        executor.shutdown(wait=True)
        logger.info("Worker stopped cleanly.")


if __name__ == "__main__":
    main()
