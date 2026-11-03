"""UC7 real development SQL/API tests with isolated fixture cleanup."""

import concurrent.futures
import json
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fastapi.testclient import TestClient
from menu_fixture import MenuFixture, t
from sqlalchemy.exc import IntegrityError

from backend.app.development_db import development_engine
from backend.app.main import create_app
from backend.app.routers.ingredient_catalog import Create
from backend.app.services import auth
from backend.app.services import ingredient_catalog as catalog

engine = development_engine()
f = MenuFixture(engine)
checks = []
created = []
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


try:
    f.create()
    email = "admin_" + f.email
    aid = auth.register(engine, "UC7 fixture", email, f.password)["maTaiKhoan"]
    f.accounts.append(aid)
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == aid)
            .values(vaiTro=auth.ADMIN)
        )
    a, student, anon = client(email), client(f.email), client()
    path = "/api/admin/ingredients"
    check("anonymous denied", anon.get(path).status_code == 401)
    check("student denied", student.get(path).status_code == 403)
    check("metadata", a.get(path + "/meta").status_code == 200)
    body = dict(
        tenNguyenLieu=f.tag + " rau",
        maNhom=f.ids["NhomNguyenLieu"],
        maDonViChuan=f.ids["gram"],
        maDonViTinhGia=f.ids["kg"],
        giaThamChieu="20000",
        factors=[dict(maDonVi=f.ids["kg"], heSoQuyDoi="1000")],
    )
    csrf = a.headers.pop("X-CSRF-Token")
    check("write CSRF required", a.post(path, json=body).status_code == 403)
    a.headers["X-CSRF-Token"] = csrf
    check(
        "conflicting factors",
        a.post(
            path,
            json=body
            | {"factors": body["factors"] + [dict(maDonVi=f.ids["kg"], heSoQuyDoi="999")]},
        ).status_code
        == 422,
    )
    r = a.post(path, json=body)
    check("create", r.status_code == 201)
    row = r.json()
    identity = row["maNguyenLieu"]
    created.append(identity)
    code = row["maNghiepVu"]
    check("separate canonical code", code.startswith("NL") and int(code[2:]) > 0)
    check(
        "duplicate normalized name",
        a.post(
            path, json=body | {"tenNguyenLieu": "  " + body["tenNguyenLieu"].upper() + "  "}
        ).status_code
        == 409,
    )
    check(
        "search",
        any(
            x["maNguyenLieu"] == identity
            for x in a.get(path, params={"q": body["tenNguyenLieu"].upper()}).json()
        ),
    )
    check("invalid price", a.post(path, json=body | {"giaThamChieu": "0"}).status_code == 422)
    check(
        "missing conversion",
        a.post(path, json=body | {"tenNguyenLieu": f.tag + " other", "factors": []}).status_code
        == 422,
    )
    check(
        "code override rejected",
        a.put(
            path + f"/{identity}",
            json=body | {"expectedToken": row["token"], "maNghiepVu": "NL999"},
        ).status_code
        == 422,
    )
    updated = a.put(
        path + f"/{identity}", json=body | {"expectedToken": row["token"], "giaThamChieu": "30000"}
    )
    check(
        "update and immutable code",
        updated.status_code == 200 and updated.json()["maNghiepVu"] == code,
    )
    check(
        "stale update rejected",
        a.put(path + f"/{identity}", json=body | {"expectedToken": row["token"]}).status_code
        == 409,
    )
    check("impact read", a.get(path + f"/{identity}/impact").status_code == 200)
    stopped = a.post(path + f"/{identity}/stop", json={"expectedToken": updated.json()["token"]})
    check("stop", stopped.status_code == 200 and stopped.json()["trangThai"] == "NGUNG_SU_DUNG")
    check("inactive duplicate contains code", code in a.post(path, json=body).text)
    check(
        "repeat stop stale",
        a.post(
            path + f"/{identity}/stop", json={"expectedToken": updated.json()["token"]}
        ).status_code
        == 409,
    )
    for name, value in [("NULL", None), ("format", "NL01"), ("unique", code)]:
        rejected = False
        try:
            with engine.begin() as cn:
                cn.execute(
                    t("NguyenLieu")
                    .update()
                    .where(t("NguyenLieu").c.maNguyenLieu == f.ids["NguyenLieu"])
                    .values(maNghiepVu=value)
                )
        except IntegrityError:
            rejected = True
        check("physical " + name, rejected)
    old = a.get(path + f"/{f.ids['NguyenLieu']}").json()
    used = {k: old[k] for k in body if k in old}
    used["expectedToken"] = old["token"]
    used["maDonViChuan"] = f.ids["kg"]
    check(
        "historical recipe prevents base change",
        a.put(path + f"/{f.ids['NguyenLieu']}", json=used).status_code == 422,
    )
    with engine.connect() as cn:
        frozen_before = [
            dict(x)
            for x in cn.execute(
                t("NguyenLieuKeHoach")
                .select()
                .where(t("NguyenLieuKeHoach").c.maNguyenLieu == f.ids["NguyenLieu"])
            ).mappings()
        ]
    used["maDonViChuan"] = old["maDonViChuan"]
    used["giaThamChieu"] = "12345"
    check(
        "used price can change",
        a.put(path + f"/{f.ids['NguyenLieu']}", json=used).status_code == 200,
    )
    with engine.connect() as cn:
        frozen_after = [
            dict(x)
            for x in cn.execute(
                t("NguyenLieuKeHoach")
                .select()
                .where(t("NguyenLieuKeHoach").c.maNguyenLieu == f.ids["NguyenLieu"])
            ).mappings()
        ]
    check(
        "catalog price preserves frozen sources",
        bool(frozen_before) and frozen_before == frozen_after,
    )
    barrier = threading.Barrier(2)

    def insert_concurrent(index):
        payload = Create(**(body | {"tenNguyenLieu": f.tag + f" concurrent {index}"})).model_dump()
        with engine.begin() as cn:
            barrier.wait(timeout=15)
            return catalog.save(cn, payload)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(insert_concurrent, i) for i in range(2)]
        outcomes = []
        for future in futures:
            result = future.result(timeout=30)
            outcomes.append(result)
            created.append(result["maNguyenLieu"])
    check("concurrent creates distinct codes", len({x["maNghiepVu"] for x in outcomes}) == 2)
finally:
    for c in clients:
        c.__exit__(None, None, None)
    with engine.begin() as cn:
        for identity in created:
            cn.execute(
                t("NguyenLieuDonVi").delete().where(t("NguyenLieuDonVi").c.maNguyenLieu == identity)
            )
            cn.execute(t("NguyenLieu").delete().where(t("NguyenLieu").c.maNguyenLieu == identity))
    f.cleanup()
    engine.dispose()
    Path("docs/04-testing/ingredient-catalog-api-results.json").write_text(
        json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8"
    )
print(f"{len(checks)} checks PASS")
