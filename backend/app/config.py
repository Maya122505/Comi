"""Environment-only configuration; importing the app never opens a database."""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    app_env: str = "development"
    storage_backend: str = "sql"
    database_url: str = field(default="", repr=False)
    gemini_api_key: str = field(default="", repr=False)
    gemini_model: str = "gemini-2.5-flash"
    firebase_project_id: str = ""
    firebase_client_email: str = field(default="", repr=False)
    firebase_private_key: str = field(default="", repr=False)
    firestore_catalog_reads: bool = False
    firestore_profile_reads: bool = False
    firestore_dish_list_reads: bool = False
    firestore_dish_detail_reads: bool = False

    @classmethod
    def from_env(cls):
        app_env = os.getenv("APP_ENV", "development")
        if app_env not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be development, test or production")
        project_id = os.getenv("FIREBASE_PROJECT_ID", "").strip()
        client_email = os.getenv("FIREBASE_CLIENT_EMAIL", "").strip()
        private_key = os.getenv("FIREBASE_PRIVATE_KEY", "").replace('\\n', "\n")
        configured_backend = os.getenv("COMI_STORAGE_BACKEND", "").strip().lower()
        credentials_file = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
        if credentials_file and configured_backend != "sql" and not all((project_id, client_email, private_key)):
            try:
                credentials = json.loads(Path(credentials_file).read_text(encoding="utf-8"))
                for supplied, key in ((project_id, "project_id"), (client_email, "client_email"), (private_key, "private_key")):
                    if supplied and supplied != credentials[key]:
                        raise ValueError("Conflicting Firebase credentials")
                project_id = credentials["project_id"]
                client_email = credentials["client_email"]
                private_key = credentials["private_key"]
            except (OSError, ValueError, KeyError, TypeError):
                raise ValueError("Firebase service account file could not be loaded") from None
        storage_backend = configured_backend or ("firestore" if all((project_id, client_email, private_key)) else "sql")
        if storage_backend not in {"sql", "firestore"}:
            raise ValueError("COMI_STORAGE_BACKEND must be sql or firestore")
        return cls(
            app_env=app_env,
            storage_backend=storage_backend,
            database_url=os.getenv("DATABASE_URL", ""),
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
            or "gemini-2.5-flash",
            firebase_project_id=project_id,
            firebase_client_email=client_email,
            firebase_private_key=private_key,
            firestore_catalog_reads=os.getenv("COMI_FIRESTORE_CATALOG_READS", "") == "1",
            firestore_profile_reads=os.getenv("COMI_FIRESTORE_PROFILE_READS", "") == "1",
            firestore_dish_list_reads=os.getenv("COMI_FIRESTORE_DISH_LIST_READS", "") == "1",
            firestore_dish_detail_reads=os.getenv("COMI_FIRESTORE_DISH_DETAIL_READS", "") == "1",
        )
