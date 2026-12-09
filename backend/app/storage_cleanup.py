"""Safely identify orphaned Supabase Storage files."""
import logging
from datetime import datetime, timedelta, timezone

from app.config import settings
from app.db import SessionLocal
from app.storage import get_supabase_client, delete

logger = logging.getLogger("worker")


def list_storage_files():
    """Recursively list file paths in the storage bucket."""
    client = get_supabase_client().storage.from_(settings.STORAGE_BUCKET)
    files = []
    folders = [""]

    while folders:
        current_folder = folders.pop()

        offset = 0
        while True:
            items = client.list(
                current_folder,
                {"limit": 100, "offset": offset},
            )

            if not items:
                break

            for item in items:
                name = item.get("name")
                if not name:
                    continue

                path = f"{current_folder}/{name}".strip("/")

                # Folder entries generally have no metadata.
                if item.get("metadata") is None:
                    folders.append(path)
                else:
                    files.append({
                        "path": path,
                        "created_at": item.get("created_at"),
                    })

            if len(items) < 100:
                break

            offset += 100

    return files


def cleanup_orphaned_storage(dry_run=True, grace_days=7):
    """
    Identify orphaned files and optionally delete them.

    Dry-run is enabled by default.
    Only files older than the grace period are considered.
    """
    if SessionLocal is None:
        logger.warning("Storage cleanup skipped: database unavailable.")
        return

    db = SessionLocal()

    try:
        from app.models import Document

        referenced_paths = set()

        documents = db.query(
            Document.storage_path,
            Document.preview_path,
        ).all()

        for storage_path, preview_path in documents:
            if storage_path:
                referenced_paths.add(storage_path)
            if preview_path:
                referenced_paths.add(preview_path)

        storage_files = list_storage_files()

        cutoff = datetime.now(timezone.utc) - timedelta(days=grace_days)
        orphaned = []

        for item in storage_files:
            path = item["path"]

            if path in referenced_paths:
                continue

            created_at = item.get("created_at")
            if not created_at:
                continue

            try:
                created = datetime.fromisoformat(
                    created_at.replace("Z", "+00:00")
                )
            except (ValueError, AttributeError):
                continue

            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)

            if created < cutoff:
                orphaned.append(path)

        logger.info(
            "Storage cleanup: %s orphaned object(s) identified. dry_run=%s",
            len(orphaned),
            dry_run,
        )

        for path in orphaned:
            logger.info("Orphan candidate: %s", path)

        if orphaned and not dry_run:
            delete(orphaned)
            logger.info(
                "Deleted %s orphaned storage object(s).",
                len(orphaned),
            )

        return orphaned

    except Exception:
        logger.exception("Storage cleanup failed.")
        raise

    finally:
        db.close()