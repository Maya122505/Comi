"""UC6.1/6.2/6.4 development API and immutable history tests."""

import concurrent.futures
import json
import sys
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlalchemy as sa
from fastapi.testclient import TestClient
from menu_fixture import MenuFixture, t

from backend.app.development_db import development_engine
from backend.app.main import create_app
from backend.app.services import auth, dish_catalog, planning, profile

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
        r = c.post("/api/auth/login", json=dict(email=email, password=f.password))
        assert r.status_code == 200, r.text
        c.headers["X-CSRF-Token"] = r.json()["csrfToken"]
    return c


def snapshot(cn):
    return {
        name: [dict(r) for r in cn.execute(t(name).select()).mappings()]
        for name in ["ThucDon", "MonTrongBua", "NguyenLieuKeHoach"]
    }


try:
    f.create()
    email = "admin_" + f.email
    aid = auth.register(engine, "Dish fixture", email, f.password)["maTaiKhoan"]
    f.accounts.append(aid)
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == aid)
            .values(vaiTro=auth.ADMIN)
        )
    a, s, n = client(email), client(f.email), client()
    with engine.begin() as cn:
        profile.save(cn, f.accounts[0], "budget", {"nganSachTuan": 500000})
        profile.save(cn, f.accounts[0], "tools", {"dungCu": [f.ids["DungCu"]]})
        profile.save(cn, f.accounts[0], "diet", {"cheDoAn": "AN_MAN", "ngayAnChay": []})
    path = "/api/admin/dishes"
    check("anonymous denied", n.get(path).status_code == 401)
    check("student denied", s.get(path).status_code == 403)
    body = dict(
        tenMon=f.tag + " new",
        huongDanCheBien="Nấu chín.",
        loaiChayMan="MAN",
        buaAn=["SANG"],
        dungCu=[f.ids["DungCu"]],
        ingredients=[dict(maNguyenLieu=f.ids["NguyenLieu"], maDonVi=f.ids["gram"], soLuong="50")],
    )
    csrf = a.headers.pop("X-CSRF-Token")
    check("CSRF required", a.post(path, json=body).status_code == 403)
    a.headers["X-CSRF-Token"] = csrf
    for field, value in [
        ("tenMon", " "),
        ("huongDanCheBien", " "),
        ("buaAn", []),
        ("dungCu", []),
        ("ingredients", []),
    ]:
        check("required " + field, a.post(path, json=body | {field: value}).status_code == 422)
    check(
        "quantity positive",
        a.post(
            path, json=body | {"ingredients": [body["ingredients"][0] | {"soLuong": "0"}]}
        ).status_code
        == 422,
    )
    check(
        "duplicate ingredient",
        a.post(path, json=body | {"ingredients": body["ingredients"] * 2}).status_code == 422,
    )
    check(
        "free text rejected",
        a.post(
            path,
            json=body
            | {
                "ingredients": [
                    dict(tenNguyenLieuMoi="free", tenDonViDeXuat="g", giaUocTinh="10", soLuong="1")
                ]
            },
        ).status_code
        == 422,
    )
    check("quote", a.post(path + "/quote", json=body).status_code == 200)
    r = a.post(path, json=body)
    check("create public", r.status_code == 201 and r.json()["trangThai"] == "CONG_KHAI")
    d = r.json()
    identity = d["maMon"]
    with engine.begin() as cn:
        check(
            "public recipe eligible for planning",
            d["maPhienBan"]
            in planning.context(cn, f.accounts[0], time.monotonic() + 15)["templates"],
        )
    check(
        "search",
        any(x["maMon"] == identity for x in a.get(path, params={"q": f.tag.upper()}).json()),
    )
    with engine.connect() as cn:
        before = snapshot(cn)
    original = a.get(path + f"/{f.ids['MonAn']}").json()
    update = {k: original[k] for k in body} | {
        "expectedToken": original["token"],
        "tenMon": f.tag + " updated",
        "ingredients": body["ingredients"],
    }
    r = a.put(path + f"/{f.ids['MonAn']}", json=update)
    check(
        "update new version",
        r.status_code == 200 and r.json()["maPhienBan"] != original["maPhienBan"],
    )
    check("stale update", a.put(path + f"/{f.ids['MonAn']}", json=update).status_code == 409)
    with engine.connect() as cn:
        after = snapshot(cn)
        old = (
            cn.execute(
                t("PhienBanMon")
                .select()
                .where(t("PhienBanMon").c.maPhienBan == original["maPhienBan"])
            )
            .mappings()
            .one()
        )
        current = cn.scalar(
            sa.select(sa.func.count())
            .select_from(t("PhienBanMon"))
            .where(
                t("PhienBanMon").c.maMon == f.ids["MonAn"],
                t("PhienBanMon").c.trangThaiPhienBan == "HIEU_LUC",
            )
        )
    check("history snapshots unchanged", before == after)
    check(
        "old version content retained",
        old["tenMon"] == original["tenMon"]
        and old["huongDanCheBien"] == original["huongDanCheBien"]
        and old["trangThaiPhienBan"] == "HET_HIEU_LUC",
    )
    check("single current version", current == 1)
    historical = s.get(f"/api/menu-items/{f.items[0]}/recipe")
    check(
        "student still reads historical recipe",
        historical.status_code == 200 and historical.json()["tenMon"] == "[Test] Món lịch sử",
    )
    stopped = a.post(path + f"/{identity}/stop", json={"expectedToken": d["token"]})
    check("stop", stopped.status_code == 200 and stopped.json()["trangThai"] == "NGUNG_PHUC_VU")
    check(
        "stale stop",
        a.post(path + f"/{identity}/stop", json={"expectedToken": d["token"]}).status_code == 409,
    )
    with engine.begin() as cn:
        check(
            "stopped recipe excluded from planning",
            d["maPhienBan"]
            not in planning.context(cn, f.accounts[0], time.monotonic() + 15)["templates"],
        )
    with engine.begin() as cn:
        cn.execute(t("BuaPhuHop").delete().where(t("BuaPhuHop").c.maPhienBan == d["maPhienBan"]))
    invalid = a.get(path + f"/{identity}").json()
    check(
        "activation validates stored required fields",
        a.post(path + f"/{identity}/activate", json={"expectedToken": invalid["token"]}).status_code
        == 422,
    )
    with engine.begin() as cn:
        cn.execute(t("BuaPhuHop").insert().values(maPhienBan=d["maPhienBan"], loaiBua="SANG"))
    check(
        "state filter",
        all(
            x["trangThai"] == "NGUNG_PHUC_VU"
            for x in a.get(path, params={"state": "NGUNG_PHUC_VU"}).json()
        ),
    )
    with engine.begin() as cn:
        cn.execute(
            t("NguyenLieu")
            .update()
            .where(t("NguyenLieu").c.maNguyenLieu == f.ids["NguyenLieu"])
            .values(trangThai="NGUNG_SU_DUNG")
        )
    check(
        "activation inactive source blocked",
        a.post(
            path + f"/{identity}/activate", json={"expectedToken": stopped.json()["token"]}
        ).status_code
        == 422,
    )
    check("create inactive source blocked", a.post(path, json=body).status_code == 422)
    with engine.begin() as cn:
        cn.execute(
            t("NguyenLieu")
            .update()
            .where(t("NguyenLieu").c.maNguyenLieu == f.ids["NguyenLieu"])
            .values(trangThai="DANG_SU_DUNG", giaThamChieu=None)
        )
    check(
        "missing price blocked",
        a.post(
            path + f"/{identity}/activate", json={"expectedToken": stopped.json()["token"]}
        ).status_code
        == 422,
    )
    with engine.begin() as cn:
        cn.execute(
            t("NguyenLieu")
            .update()
            .where(t("NguyenLieu").c.maNguyenLieu == f.ids["NguyenLieu"])
            .values(giaThamChieu="20000")
        )
    activated = a.post(
        path + f"/{identity}/activate", json={"expectedToken": stopped.json()["token"]}
    )
    check(
        "activate live estimate",
        activated.status_code == 200 and activated.json()["quote"]["complete"],
    )
    check("activation no new version", activated.json()["maPhienBan"] == d["maPhienBan"])
    check(
        "activation quote uses current price",
        activated.json()["quote"]["tongDuKien"]
        == a.post(path + "/quote", json=body).json()["tongDuKien"],
    )
    stopped = a.post(
        path + f"/{identity}/stop", json={"expectedToken": activated.json()["token"]}
    ).json()
    updated = a.put(
        path + f"/{identity}",
        json=body | {"expectedToken": stopped["token"], "tenMon": f.tag + " stopped edit"},
    )
    check(
        "edit stopped retains state",
        updated.status_code == 200 and updated.json()["trangThai"] == "NGUNG_PHUC_VU",
    )
    # Same expected token across transactions: only one edit may publish.
    payload = body | {"expectedToken": updated.json()["token"]}

    def concurrent_edit(i):
        try:
            with engine.begin() as cn:
                return dish_catalog.save(cn, payload | {"tenMon": f.tag + f" race {i}"}, identity)[
                    "maPhienBan"
                ]
        except auth.AuthError as error:
            return error.status

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        out = list(pool.map(concurrent_edit, [1, 2]))
    check("concurrent edit one winner", out.count(409) == 1)
    current = a.get(path + f"/{identity}").json()
    import backend.app.services.db_integrity as integrity

    real = integrity.replace_recipe_version

    def fail_after_insert(*args, **kwargs):
        real(*args, **kwargs)
        raise RuntimeError("fixture after version insertion")

    with engine.connect() as cn:
        count = cn.scalar(
            sa.select(sa.func.count())
            .select_from(t("PhienBanMon"))
            .where(t("PhienBanMon").c.maMon == identity)
        )
    with patch(
        "backend.app.services.dish_catalog.replace_recipe_version", side_effect=fail_after_insert
    ):
        check(
            "failure sanitized",
            a.put(
                path + f"/{identity}", json=body | {"expectedToken": current["token"]}
            ).status_code
            == 500,
        )
    with engine.connect() as cn:
        aftercount = cn.scalar(
            sa.select(sa.func.count())
            .select_from(t("PhienBanMon"))
            .where(t("PhienBanMon").c.maMon == identity)
        )
    check(
        "failed edit rolls back all links",
        count == aftercount and a.get(path + f"/{identity}").json()["token"] == current["token"],
    )
    check("no destructive delete", a.delete(path + f"/{identity}").status_code == 405)
finally:
    for c in clients:
        c.__exit__(None, None, None)
    f.cleanup()
    engine.dispose()
    Path("docs/04-testing/dish-catalog-api-results.json").write_text(
        json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8"
    )
print(f"{len(checks)} dish catalog checks PASS")
