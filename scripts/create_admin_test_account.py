"""User-authorized local admin test account. Never promote/reset existing accounts."""

import json
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sqlalchemy as sa

from backend.app.development_db import development_engine, require_development
from backend.app.services import auth

require_development()
email = "admin.test@example.com"
engine = development_engine()
with engine.begin() as cn:
    existing = cn.execute(
        sa.select(auth.ACCOUNT.c.maTaiKhoan)
        .where(auth.ACCOUNT.c.emailChuanHoa == email)
        .with_hint(auth.ACCOUNT, "WITH (UPDLOCK,HOLDLOCK)", dialect_name="mssql")
    ).one_or_none()
    if existing is not None:
        raise RuntimeError("Account already exists: refusing role/password changes")
    password = "Admin!" + secrets.token_urlsafe(20)
    now = auth.utcnow()
    identity = cn.execute(
        auth.ACCOUNT.insert().values(
            hoTen="Quản trị viên thử nghiệm",
            email=email,
            emailChuanHoa=email,
            matKhauHash=auth.password_hash(password),
            vaiTro=auth.ADMIN,
            trangThai=auth.ACTIVE,
            soLanDangNhapSai=0,
            khoaDangNhapDen=None,
            ngayTao=now,
            ngayCapNhat=now,
        )
    ).inserted_primary_key[0]
engine.dispose()
# Ignored local handoff only; password never goes into docs/evidence or tracked source.
Path(".tmp/admin-test-credentials.json").write_text(
    json.dumps({"email": email, "password": password, "maTaiKhoan": identity}, ensure_ascii=False),
    encoding="utf-8",
)
print("Development admin created; credentials saved to ignored local handoff file")
