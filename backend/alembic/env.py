"""Authorized RC1 development migration environment."""

from alembic import context

from backend.app.development_db import development_engine, require_development
from backend.app.models import metadata

require_development()
if context.is_offline_mode():
    raise RuntimeError("Use the guarded development deploy script for online migration")
provided = context.config.attributes.get("connection")
if provided is not None:
    if provided.exec_driver_sql("SELECT DB_NAME()").scalar_one() not in {
        "Comi_Development",
        "MamPlan_PatchA_Rehearsal",
        "MamPlan_Lean_Rehearsal_02",
    }:
        raise RuntimeError("Migration connection outside authorized development allowlist")
    context.configure(
        connection=provided,
        target_metadata=metadata,
        version_table_schema="dbo",
        transaction_per_migration=True,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = development_engine()
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=metadata,
                version_table_schema="dbo",
                transaction_per_migration=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
