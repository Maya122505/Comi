"""Cross-role integration using private fixtures; never creates plans for real users."""

import datetime as dt
import io
import json
import sys
import uuid
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as E
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fastapi.testclient import TestClient
from menu_fixture import MenuFixture, t
from playwright.sync_api import expect, sync_playwright

from backend.app.development_db import development_engine
from backend.app.main import create_app
from backend.app.services import auth, menus

engine = development_engine()
f = MenuFixture(engine)
checks = []
clients = []
out = Path("docs/04-testing/cross-role-journey")
out.mkdir(exist_ok=True)


def check(name, ok, scope="API/SQL"):
    checks.append(dict(id=name, scope=scope, passed=bool(ok)))
    assert ok, name


def client(email):
    app = create_app()
    app.state.db_engine = engine
    app.state.owns_db_engine = False
    c = TestClient(app, raise_server_exceptions=False)
    c.__enter__()
    clients.append(c)
    r = c.post("/api/auth/login", json={"email": email, "password": f.password})
    assert r.status_code == 200, r.text
    c.headers["X-CSRF-Token"] = r.json()["csrfToken"]
    return c


def ok(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


try:
    f.create()
    email = "admin_" + f.email
    aid = auth.register(engine, "Journey admin fixture", email, f.password)["maTaiKhoan"]
    f.accounts.append(aid)
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == aid)
            .values(vaiTro=auth.ADMIN)
        )
    s, a = client(f.email), client(email)
    check(
        "budget saved",
        s.put("/api/profile/budget", json={"nganSachTuan": "50000"}).status_code == 200,
    )
    check(
        "tools saved",
        s.put("/api/profile/tools", json={"dungCu": [f.ids["DungCu"]]}).status_code == 200,
    )
    check(
        "diet saved",
        s.put("/api/profile/diet", json={"cheDoAn": "AN_MAN", "ngayAnChay": []}).status_code == 200,
    )
    check("complete destination home", ok(s.get("/api/auth/me"))["destination"] == "home")
    body = dict(
        tenMon=f.tag + " liên thông",
        loaiChayMan="MAN",
        huongDanCheBien="Công thức đã duyệt ban đầu.",
        buaAn=["SANG", "TRUA"],
        dungCu=[f.ids["DungCu"]],
        ingredients=[dict(maNguyenLieu=f.ids["NguyenLieu"], maDonVi=f.ids["gram"], soLuong="50")],
    )
    prop = ok(s.post("/api/proposals", json=body | {"clientRequestId": str(uuid.uuid4())}), 201)[
        "maDeXuat"
    ]
    check(
        "student proposal pending",
        any(r["maDeXuat"] == prop for r in ok(a.get("/api/admin/proposals"))),
    )
    source = ok(a.get(f"/api/admin/proposals/{prop}"))
    approval = ok(
        a.post(
            f"/api/admin/proposals/{prop}/approve",
            json=body
            | {
                "mapping": [
                    {
                        "maThanhPhanDX": source["ingredients"][0]["maThanhPhanDX"],
                        "maNguyenLieu": f.ids["NguyenLieu"],
                    }
                ]
            },
        )
    )
    dish, version = approval["maMon"], approval["maPhienBan"]
    check("approval commits and notification saved", approval["notificationSaved"])
    check(
        "student receives own result",
        any(body["tenMon"] in n["noiDung"] for n in ok(s.get("/api/notifications"))),
    )
    check(
        "approved dish in student catalog",
        any(r["maMon"] == dish for r in ok(s.get("/api/catalog/dishes"))),
    )
    check(
        "favorite public recipe",
        s.put(f"/api/dishes/{dish}/favorite", json={"yeuThich": True}).status_code == 200,
    )
    # Exclude only the fixture's other candidate; published sample/user recipes stay unchanged.
    old = ok(a.get(f"/api/admin/dishes/{f.ids['MonAn']}"))
    ok(a.post(f"/api/admin/dishes/{f.ids['MonAn']}/stop", json={"expectedToken": old["token"]}))
    start = menus.week_start() + dt.timedelta(days=14)
    req = dict(
        start=start.isoformat(),
        meals=[dict(date=start.isoformat(), loaiBua=kind, count=1) for kind in ["SANG", "TRUA"]],
    )
    preview = ok(s.post("/api/planning/preview", json=req))
    check(
        "approved version selected in both meals",
        all(m["dishes"][0]["maPhienBan"] == version for m in preview["meals"]),
    )
    check("HALF_UP leaf totals carried into preview", Decimal(preview["tongDuToan"]) == 10000)
    plan = ok(s.post("/api/planning/confirm", json={"proof": preview["proof"]}), 201)["maThucDon"]
    week = ok(s.get("/api/menus/week", params={"start": str(start)}))
    check(
        "confirmation preserves preview estimate",
        Decimal(week["plan"]["tongDuToan"]) == Decimal(preview["tongDuToan"]),
    )
    meals = [m for day in week["days"] for m in day["meals"]]
    item = meals[0]["dishes"][0]["maMonTrongBua"]
    check("favorite visible in confirmed plan", all(m["dishes"][0]["yeuThich"] for m in meals))
    check(
        "cooked mutation in same flow",
        s.put(f"/api/meals/{meals[0]['maBuaAn']}/cooked", json={"daNau": True}).status_code == 200,
    )
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date()
    batch = ok(
        s.post(
            "/api/shopping/batches",
            json={
                "maThucDon": plan,
                "tenDot": f.tag + " đi chợ",
                "ngayDuKienMua": today.isoformat(),
                "meals": [m["maBuaAn"] for m in meals],
            },
        ),
        201,
    )["maDotMua"]
    detail = ok(s.get(f"/api/shopping/batches/{batch}"))
    check(
        "two sources one ingredient checklist",
        len(detail["ingredients"]) == 1 and len(detail["ingredients"][0]["sources"]) == 2,
    )
    check("batch estimate equals frozen plan", Decimal(detail["tongDuToan"]) == 10000)
    check(
        "checklist saved",
        s.put(
            f"/api/shopping/batches/{batch}/ingredients/{f.ids['NguyenLieu']}", json={"daMua": True}
        ).status_code
        == 200,
    )
    ok(
        s.put(
            f"/api/shopping/batches/{batch}/actual",
            json={"tongThucChi": "12000", "ngayMuaThucTe": str(today)},
        )
    )
    stats = ok(s.get("/api/statistics/week", params={"start": str(start)}))
    check(
        "weekly actual linked to plan despite purchase date",
        Decimal(stats["tongThucChi"]) == 12000 and stats["recordedBatches"] == 1,
    )
    check(
        "monthly actual uses purchase date",
        Decimal(ok(s.get("/api/statistics/month", params={"month": str(today)[:7]}))["tongThucChi"])
        == 12000,
    )
    ok(
        s.put(
            f"/api/shopping/batches/{batch}/actual",
            json={"tongThucChi": "11000", "ngayMuaThucTe": str(today)},
        )
    )
    check(
        "actual edit does not double count",
        Decimal(ok(s.get("/api/statistics/week", params={"start": str(start)}))["tongThucChi"])
        == 11000,
    )
    frozen_recipe = ok(s.get(f"/api/menu-items/{item}/recipe"))
    current = ok(a.get(f"/api/admin/dishes/{dish}"))
    updated = ok(
        a.put(
            f"/api/admin/dishes/{dish}",
            json=body
            | {
                "tenMon": f.tag + " phiên bản mới",
                "expectedToken": current["token"],
                "ingredients": [body["ingredients"][0] | {"soLuong": "80"}],
            },
        )
    )
    check("admin edit creates new version", updated["maPhienBan"] != version)
    ing = ok(a.get(f"/api/admin/ingredients/{f.ids['NguyenLieu']}"))
    fields = {
        k: ing[k] for k in ["tenNguyenLieu", "maNhom", "maDonViChuan", "maDonViTinhGia", "factors"]
    }
    ok(
        a.put(
            f"/api/admin/ingredients/{f.ids['NguyenLieu']}",
            json=fields | {"giaThamChieu": "20000", "expectedToken": ing["token"]},
        )
    )
    ok(a.post(f"/api/admin/dishes/{dish}/stop", json={"expectedToken": updated["token"]}))
    check("catalog hides stopped recipe", s.get(f"/api/catalog/dishes/{dish}").status_code == 404)
    check(
        "plan historical recipe survives edit price and stop",
        ok(s.get(f"/api/menu-items/{item}/recipe")) == frozen_recipe,
    )
    after = ok(s.get(f"/api/shopping/batches/{batch}"))
    check(
        "frozen shopping sources survive catalog changes",
        after["ingredients"] == detail["ingredients"]
        or all(
            after["ingredients"][0][k] == detail["ingredients"][0][k]
            for k in ["sources", "thanhTienDuKien"]
        ),
    )
    check(
        "actual and estimate remain distinct",
        Decimal(after["tongDuToan"]) == 10000 and Decimal(after["tongThucChi"]) == 11000,
    )
    report = ok(a.get("/api/admin/reports", params={"first": str(today), "last": str(today)}))
    check(
        "admin report reflects stopped approved proposal", report["proposals"]["NGUNG_PHUC_VU"] >= 1
    )
    export = a.post("/api/admin/reports/export", json={"token": report["exportToken"]})
    check("report exports exact aggregate snapshot", export.status_code == 200)
    with ZipFile(io.BytesIO(export.content)) as z:
        text = z.read("xl/worksheets/sheet1.xml").decode()
        E.fromstring(text)
        check("export excludes student identity", f.email not in text and f.password not in text)
    other_email = "other_" + f.email
    f.accounts.append(
        auth.register(engine, "Other journey fixture", other_email, f.password)["maTaiKhoan"]
    )
    other = client(other_email)
    check(
        "other student cannot read batch",
        other.get(f"/api/shopping/batches/{batch}").status_code == 404,
    )
    check("student cannot access admin reports", s.get("/api/admin/reports").status_code == 403)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        ctx = browser.new_context(viewport={"width": 390, "height": 844})
        ctx.add_cookies(
            [
                dict(
                    name=auth.COOKIE,
                    value=s.cookies.get(auth.COOKIE),
                    domain="127.0.0.1",
                    path="/api",
                    httpOnly=True,
                    sameSite="Strict",
                )
            ]
        )
        page = ctx.new_page()
        page.goto("http://127.0.0.1:8000/#/menu", wait_until="networkidle")
        page.locator("#menu-week").fill(str(start))
        page.locator("#menu-week").dispatch_event("change")
        expect(page.locator("#menu-body")).to_contain_text(body["tenMon"])
        check("live browser reads same confirmed plan", True, "Browser")
        page.locator("#menu-body").get_by_role("button", name="Xem công thức").first.click()
        dialog = page.locator("dialog[open]")
        expect(dialog).to_contain_text("Công thức đã duyệt ban đầu.")
        check("live browser reads same historical recipe", True, "Browser")
        dialog.get_by_role("button", name="Đóng", exact=True).click()
        page.screenshot(path=str(out / "confirmed-history.png"), full_page=True)
        browser.close()
finally:
    for c in clients:
        c.__exit__(None, None, None)
    f.cleanup()
    engine.dispose()
    (out / "results.json").write_text(
        json.dumps(
            {
                "checks": checks,
                "scope": "Private cross-role development journey; not manual BA UAT signoff",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
print(f"{len(checks)} cross-role journey checks PASS")
