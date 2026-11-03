"""Read existing business fields only; no implicit schema creation."""

import hashlib
import json

import sqlalchemy as sa

from backend.app.models import metadata

NEW = {"clientRequestId", "requestPayloadHash"}


def fingerprint(cn):
    return hashlib.sha256(
        json.dumps(
            {
                n: sorted(
                    repr(tuple(r))
                    for r in cn.execute(sa.select(*[c for c in obj.c if c.name not in NEW]))
                )
                for n, obj in metadata.tables.items()
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()
