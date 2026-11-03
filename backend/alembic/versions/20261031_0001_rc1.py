"""Approved RC1 baseline: 29 business tables; development only.

Revision ID: 20261031_0001
"""

import hashlib
import json
from pathlib import Path

from alembic import op

from backend.app.development_db import require_development
from backend.app.models.schema import build_metadata

revision = "20261031_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    path = Path(__file__).resolve().parents[1] / "rc1.json"
    expected = (
        (Path(__file__).resolve().parents[3] / "docs/02-architecture/rc1-approved-sha256.txt")
        .read_text()
        .strip()
    )
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise RuntimeError("Frozen approved RC1 manifest changed; schema change requires approval")
    metadata = build_metadata(json.loads(path.read_text(encoding="utf8")))
    metadata.create_all(op.get_bind(), checkfirst=False)


def downgrade():
    raise RuntimeError("Destructive downgrade is not authorized; request explicit approval")
