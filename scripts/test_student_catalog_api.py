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
from backend.app.services.db_integrity import replace_recipe_version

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
    with engine.begin() as cn:
        for index in range(22):
            dish = cn.execute(
                t("MonAn")
                .insert()
                .values(trangThai="CONG_KHAI", ngayTao=auth.utcnow(), ngayCapNhat=None)
            ).inserted_primary_key[0]
            replace_recipe_version(
                cn,
                dish,
                dict(
                    tenMon=f"{f.tag} món {index:02d}",
                    loaiChayMan="MAN",
                    huongDanCheBien="Công thức kiểm thử.",
                    ngayTao=auth.utcnow(),
                ),
                [dict(maNguyenLieu=f.ids["NguyenLieu"], maDonVi=f.ids["gram"], soLuong=70)],
                [f.ids["DungCu"]],
                ["SANG"],
            )
    s, n = client(f.email), client()
    path = "/api/catalog/dishes"
    id = f.ids["MonAn"]
    check("anonymous denied", n.get(path).status_code == 401)
    rows = s.get(path)
    check(
        "default pagination contract",
        rows.status_code == 200
        and rows.json()["page"] == 1
        and rows.json()["pageSize"] == 21
        and len(rows.json()["items"]) <= 21,
    )
    selected_page = s.get(path, params={"q": "MÓN MỚI"})
    selected = next(r for r in selected_page.json()["items"] if r["maMon"] == id)
    check("incomplete profile may browse", selected_page.status_code == 200)
    check(
        "current version only",
        selected["maPhienBan"] == f.versions[-1] and selected["tenMon"] == "[Test] Món mới",
    )
    page_one = s.get(path, params={"q": f.tag})
    page_two = s.get(path, params={"q": f.tag, "page": 2})
    page_three = s.get(path, params={"q": f.tag, "page": 3})
    first_ids = [r["maMon"] for r in page_one.json()["items"]]
    second_ids = [r["maMon"] for r in page_two.json()["items"]]
    check(
        "server-side page boundary and ordering",
        len(first_ids) == 21
        and page_one.json()["hasMore"]
        and len(second_ids) == 1
        and not page_two.json()["hasMore"]
        and first_ids == sorted(first_ids)
        and second_ids == sorted(second_ids)
        and len(set(first_ids + second_ids)) == 22,
    )
    check("page lower bound", s.get(path, params={"page": 0}).status_code == 422)
    check(
        "page beyond results is empty",
        page_three.status_code == 200
        and page_three.json()["items"] == []
        and page_three.json()["page"] == 3
        and not page_three.json()["hasMore"],
    )
    check(
        "NFC casefold search",
        any(
            r["maMon"] == id
            for r in s.get(path, params={"q": "MÓN MỚI"}).json()["items"]
        ),
    )
    check(
        "accents preserved",
        not any(
            r["maMon"] == id for r in s.get(path, params={"q": "mon moi"}).json()["items"]
        ),
    )
    check(
        "literal wildcard search",
        s.get(path, params={"q": f"{f.tag}%_["}).json()["items"] == [],
    )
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
    check(
        "catalog not personalized",
        any(r["maMon"] == id for r in s.get(path, params={"q": "MÓN MỚI"}).json()["items"]),
    )
    saved = s.put(f"/api/dishes/{id}/favorite", json={"yeuThich": True})
    check("favorite existing endpoint", saved.status_code == 200)
    check(
        "favorite reflected in list",
        next(
            r
            for r in s.get(path, params={"q": "MÓN MỚI"}).json()["items"]
            if r["maMon"] == id
        )["yeuThich"],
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
    check(
        "stopped excluded",
        not any(r["maMon"] == id for r in s.get(path, params={"q": "MÓN MỚI"}).json()["items"]),
    )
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
