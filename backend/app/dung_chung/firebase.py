"""Optional Firestore client factory.

The application remains SQL-backed until each domain is migrated deliberately.
Firebase credentials are read only from environment variables; no service-account
file is committed or loaded from the repository.
"""

from __future__ import annotations

import base64
import hashlib
import json
import threading
from typing import Any


class FirebaseNotConfigured(RuntimeError):
    """Raised when a Firestore operation is requested without credentials."""


_lock = threading.Lock()
_clients: dict[tuple[str, str, str], Any] = {}


def legacy_document_id(*primary_keys: Any) -> str:
    """Match the stable composite-key encoding used by the SQL staging importer."""
    raw = json.dumps(list(primary_keys), ensure_ascii=False, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii").rstrip("=")


def transaction_snapshot(transaction: Any, reference: Any) -> Any:
    """Read a single document from the transaction's snapshot stream."""
    result = transaction.get(reference)
    if hasattr(result, "to_dict"):
        return result
    return next(iter(result))


def get_firestore_client(
    project_id: str = "", client_email: str = "", private_key: str = ""
) -> Any:
    """Return a Firestore client from explicit environment-derived credentials.

    This function is lazy so local development and existing SQL flows continue to
    work without Firebase dependencies or credentials. The dependency is required
    only when a migrated repository calls this factory.
    """

    if not project_id or not client_email or not private_key:
        raise FirebaseNotConfigured(
            "Set FIREBASE_PROJECT_ID, FIREBASE_CLIENT_EMAIL and FIREBASE_PRIVATE_KEY."
        )
    try:
        import firebase_admin
        from firebase_admin import credentials, firestore
    except ImportError as exc:  # pragma: no cover - depends on deployment extras
        raise FirebaseNotConfigured(
            "Install firebase-admin before enabling the Firestore repository."
        ) from exc

    key = (project_id, client_email, hashlib.sha256(private_key.encode()).hexdigest())
    with _lock:
        if key not in _clients:
            name = f"comi-{hashlib.sha256(repr(key).encode()).hexdigest()[:20]}"
            try:
                app = firebase_admin.get_app(name)
            except ValueError:
                app = firebase_admin.initialize_app(
                    credentials.Certificate(
                        {
                            "type": "service_account",
                            "project_id": project_id,
                            "client_email": client_email,
                            "private_key": private_key.replace("\\n", "\n"),
                            "token_uri": "https://oauth2.googleapis.com/token",
                        }
                    ),
                    name=name,
                )
            _clients[key] = firestore.client(app=app)
        return _clients[key]
