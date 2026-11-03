"""UC1 step8 and exception8a: confirmed session versus profile availability."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fastapi.testclient import TestClient
from menu_fixture import MenuFixture, t
from sqlalchemy.exc import SQLAlchemyError

from backend.app.development_db import development_engine
from backend.app.main import create_app
from backend.app.services import auth, profile

engine = development_engine()
f = MenuFixture(engine)
clients = []
checks = []


def check(name, ok):
    checks.append(dict(id=name, passed=bool(ok)))
    assert ok, name


def client():
    app = create_app()
    app.state.db_engine = engine
    app.state.owns_db_engine = False
    c = TestClient(app, raise_server_exceptions=False)
    c.__enter__()
    clients.append(c)
    return c


def login(c, email):
    return c.post("/api/auth/login", json={"email": email, "password": f.password})


try:
    f.create()
    a = client()
    r = login(a, f.email)
    check(
        "incomplete directs profile",
        r.status_code == 200
        and r.json()["destination"] == "profile"
        and r.json()["profileComplete"] is False,
    )
    with engine.begin() as cn:
        profile.save(cn, f.accounts[0], "budget", {"nganSachTuan": 500000})
        profile.save(cn, f.accounts[0], "tools", {"dungCu": [f.ids["DungCu"]]})
        profile.save(cn, f.accounts[0], "diet", {"cheDoAn": "AN_MAN", "ngayAnChay": []})
    b = client()
    r = login(b, f.email)
    check(
        "complete directs home",
        r.status_code == 200
        and r.json()["destination"] == "home"
        and not r.json()["profileLoadError"],
    )
    c = client()
    with patch(
        "backend.app.services.profile.current",
        side_effect=SQLAlchemyError("private SQL fixture message"),
    ):
        failed_profile = login(c, f.email)
    data = failed_profile.json()
    check(
        "profile failure retains successful auth",
        failed_profile.status_code == 200 and auth.COOKIE in c.cookies,
    )
    check(
        "profile failure completeness unknown",
        data["profileComplete"] is None
        and data["destination"] is None
        and data["profileLoadError"] is True,
    )
    check("no internal error detail leaked", "private SQL" not in failed_profile.text)
    retry = c.get("/api/auth/me")
    check(
        "retry recovers without password",
        retry.status_code == 200 and retry.json()["destination"] == "home",
    )
    with patch("backend.app.services.profile.current", side_effect=SQLAlchemyError("fixture")):
        r = c.get("/api/auth/me")
    check(
        "me profile outage does not revoke session",
        r.status_code == 200 and r.json()["profileLoadError"],
    )
    email = "admin_" + f.email
    aid = auth.register(engine, "Destination fixture admin", email, f.password)["maTaiKhoan"]
    f.accounts.append(aid)
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == aid)
            .values(vaiTro=auth.ADMIN)
        )
    with patch(
        "backend.app.services.profile.current", side_effect=SQLAlchemyError("fixture")
    ) as spy:
        r = login(client(), email)
        check(
            "admin does not depend on student profile",
            r.status_code == 200 and r.json()["destination"] == "admin" and spy.call_count == 0,
        )
finally:
    for c in clients:
        c.__exit__(None, None, None)
    f.cleanup()
    engine.dispose()
    Path("docs/04-testing/login-destination-api-results.json").write_text(
        json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8"
    )
print(f"{len(checks)} login destination API checks PASS")
