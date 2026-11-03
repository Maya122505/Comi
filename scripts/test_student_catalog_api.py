"""OQ14 catalog versus historical recipes, favorites and student authorization."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fastapi.testclient import TestClient
from menu_fixture import MenuFixture, t

from backend.app.development_db import development_engine
from backend.app.main import create_app
from backend.app.services import auth, profile

engine = development_engine()
f = MenuFixture(engine)
checks = []
clients = []


def check(name, value):
    checks.append(dict(id=name, passed=bool(value)))
    assert value, name


def client(email=None):
    app = create_app()
    app.state.db_engine = engine
    app.state.owns_db_engine = False
    c = TestClient(app, raise_server_exceptions=False)
    c.__enter__()
    clients.append(c)
    if email:
        r = c.post("/api/auth/login", json={"email": email, "password": f.password})
        assert r.status_code == 200, r.text
        c.headers["X-CSRF-Token"] = r.json()["csrfToken"]
    return c


try:
    f.create()
    s, n = client(f.email), client()
    path = "/api/catalog/dishes"
    id = f.ids["MonAn"]
    check("anonymous denied", n.get(path).status_code == 401)
    rows = s.get(path)
    check(
        "incomplete profile may browse",
        rows.status_code == 200 and any(r["maMon"] == id for r in rows.json()),
    )
    selected = next(r for r in rows.json() if r["maMon"] == id)
    check(
        "current version only",
        selected["maPhienBan"] == f.versions[-1] and selected["tenMon"] == "[Test] Món mới",
    )
    check(
        "NFC casefold search",
        any(r["maMon"] == id for r in s.get(path, params={"q": "MÓN MỚI"}).json()),
    )
    check(
        "accents preserved",
        not any(r["maMon"] == id for r in s.get(path, params={"q": "mon moi"}).json()),
    )
    check("literal wildcard search", s.get(path, params={"q": "%_["}).json() == [])
    d = s.get(path + f"/{id}")
    check("current detail", d.status_code == 200 and d.json()["huongDanCheBien"] == "Các bước mới.")
    check("version tool snapshot", d.json()["tools"] == ["[Test] Chảo mới"])
    history = s.get(f"/api/menu-items/{f.items[0]}/recipe")
    check(
        "history retains old recipe",
        history.status_code == 200
        and history.json()["tenMon"] == "[Test] Món lịch sử"
        and history.json()["tools"] == ["[Test] Chảo cũ"],
    )
    check("no invented estimate", "chiPhiChot" not in d.json() and "nganSach" not in d.json())
    with engine.begin() as cn:
        profile.save(
            cn, f.accounts[0], "avoid", {"diUng": [f.ids["NguyenLieu"]], "khongMuonAn": []}
        )
    check("catalog not personalized", any(r["maMon"] == id for r in s.get(path).json()))
    saved = s.put(f"/api/dishes/{id}/favorite", json={"yeuThich": True})
    check("favorite existing endpoint", saved.status_code == 200)
    check(
        "favorite reflected in list",
        next(r for r in s.get(path).json() if r["maMon"] == id)["yeuThich"],
    )
    check("favorite reflected in detail", s.get(path + f"/{id}").json()["yeuThich"])
    s.put(f"/api/dishes/{id}/favorite", json={"yeuThich": True})
    with engine.connect() as cn:
        count = cn.exec_driver_sql(
            "SELECT COUNT(*) FROM dbo.YeuThich WHERE maTaiKhoan=? AND maMon=?", (f.accounts[0], id)
        ).scalar_one()
    check("favorite idempotent", count == 1)
    s.put(f"/api/dishes/{id}/favorite", json={"yeuThich": False})
    check("unfavorite reflected", not s.get(path + f"/{id}").json()["yeuThich"])
    with engine.begin() as cn:
        cn.execute(
            t("MonAn").update().where(t("MonAn").c.maMon == id).values(trangThai="NGUNG_PHUC_VU")
        )
    check("stopped excluded", not any(r["maMon"] == id for r in s.get(path).json()))
    check("stopped detail denied", s.get(path + f"/{id}").status_code == 404)
    check(
        "stopped history accessible",
        s.get(f"/api/menu-items/{f.items[0]}/recipe").status_code == 200,
    )
    email = "admin_" + f.email
    aid = auth.register(engine, "Catalog fixture admin", email, f.password)["maTaiKhoan"]
    f.accounts.append(aid)
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == aid)
            .values(vaiTro=auth.ADMIN)
        )
    a = client(email)
    check("admin uses separate catalog", a.get(path).status_code == 403)
    check("unknown dish", s.get(path + "/999999999999").status_code == 404)
finally:
    for c in clients:
        c.__exit__(None, None, None)
    f.cleanup()
    engine.dispose()
    Path("docs/04-testing/student-catalog-api-results.json").write_text(
        json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8"
    )
print(f"{len(checks)} student catalog API checks PASS")
