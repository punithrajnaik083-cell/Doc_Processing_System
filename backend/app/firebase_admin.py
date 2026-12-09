from pathlib import Path

import firebase_admin
from firebase_admin import credentials

from app.config import settings


def initialize_firebase():
    try:
        return firebase_admin.get_app()
    except ValueError:
        pass

    configured_path = settings.FIREBASE_SERVICE_ACCOUNT_PATH

    if not configured_path:
        raise RuntimeError(
            "FIREBASE_SERVICE_ACCOUNT_PATH is not configured"
        )

    service_account_path = Path(configured_path)

    if not service_account_path.is_absolute():
        service_account_path = Path(__file__).resolve().parent.parent / service_account_path

    if not service_account_path.is_file():
        raise RuntimeError(
            f"Firebase service account file not found: {service_account_path}"
        )

    credential = credentials.Certificate(str(service_account_path))

    return firebase_admin.initialize_app(credential)