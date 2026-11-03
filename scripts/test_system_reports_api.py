"""UC8 development cohorts, state transitions, privacy and XLSX snapshots."""

import datetime as dt
import io
import json
import sys
from pathlib import Path
from xml.etree import ElementTree as E
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fastapi.testclient import TestClient
from menu_fixture import MenuFixture, t

from backend.app.development_db import development_engine
from backend.app.main import create_app
from backend.app.services import auth

engine = development_engine()
f = MenuFixture(engine)
checks = []
clients = []


def check(name, ok):
    checks.append(dict(id=name, passed=bool(ok)))
    assert ok, name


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
    aid = auth.register(engine, "Report fixture", email, f.password)["maTaiKhoan"]
    f.accounts.append(aid)
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == aid)
            .values(vaiTro=auth.ADMIN)
        )
    a, s, n = client(email), client(f.email), client()
    path = "/api/admin/reports"
    params = dict(first="2020-05-01", last="2020-05-02")
    check("anonymous denied", n.get(path).status_code == 401)
    check("student denied", s.get(path).status_code == 403)
    base = a.get(path, params=params)
    check("initial report", base.status_code == 200)
    base = base.json()
    for p in [
        dict(first="2020-05-01"),
        dict(first="2020-05-03", last="2020-05-01"),
        dict(first="9999-01-01", last="9999-01-02"),
        dict(first="bad", last="2020-05-02"),
    ]:
        check("invalid period " + str(p), a.get(path, params=p).status_code == 422)
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == f.accounts[0])
            .values(ngayTao=dt.datetime(2020, 4, 30, 17))
        )
        cn.execute(
            t("ThucDon")
            .update()
            .where(t("ThucDon").c.maThucDon == f.ids["ThucDon"])
            .values(ngayXacNhan=dt.datetime(2020, 5, 2, 16, 59, 59))
        )
        cn.execute(
            t("YeuThich")
            .insert()
            .values(
                maTaiKhoan=f.accounts[0], maMon=f.ids["MonAn"], ngayThem=dt.datetime(2020, 5, 1, 17)
            )
        )
        for state in ["CHO_DUYET", "TU_CHOI", "DA_DUYET"]:
            cn.execute(
                t("DeXuatMon")
                .insert()
                .values(
                    maNguoiGui=f.accounts[0],
                    tenMon=f.tag + " " + state,
                    loaiChayMan="MAN",
                    huongDanCheBien="Nấu chín.",
                    trangThaiDuyet=state,
                    ngayGui=dt.datetime(2020, 5, 1, 12),
                    maMonSauDuyet=f.ids["MonAn"] if state == "DA_DUYET" else None,
                    maPhienBanSauDuyet=f.versions[-1] if state == "DA_DUYET" else None,
                )
            )
    r = a.get(path, params=params)
    check("aggregate report", r.status_code == 200)
    data = r.json()
    check("student registration UTC inclusive", data["students"] == base["students"] + 1)
    check("confirmed timestamp not plan week", data["plans"] == base["plans"] + 1)
    check("proposal sent cohort", data["proposalTotal"] == base["proposalTotal"] + 3)
    check("pending count", data["proposals"]["CHO_DUYET"] == base["proposals"]["CHO_DUYET"] + 1)
    check("rejected count", data["proposals"]["TU_CHOI"] == base["proposals"]["TU_CHOI"] + 1)
    check(
        "approved public count",
        data["proposals"]["CONG_KHAI"] == base["proposals"]["CONG_KHAI"] + 1,
    )
    check(
        "favorite current link",
        sum(x["count"] for x in data["favorites"])
        == sum(x["count"] for x in base["favorites"]) + 1,
    )
    public_token = data["exportToken"]
    with engine.begin() as cn:
        cn.execute(
            t("MonAn")
            .update()
            .where(t("MonAn").c.maMon == f.ids["MonAn"])
            .values(trangThai="NGUNG_PHUC_VU")
        )
    stopped = a.get(path, params=params).json()
    check(
        "approved stopped mapping",
        stopped["proposals"]["NGUNG_PHUC_VU"] == data["proposals"]["NGUNG_PHUC_VU"] + 1
        and stopped["proposals"]["CONG_KHAI"] == data["proposals"]["CONG_KHAI"] - 1,
    )
    check("cohort total stable after stop", stopped["proposalTotal"] == data["proposalTotal"])
    exported = a.post(path + "/export", json=dict(token=public_token))
    check("XLSX export", exported.status_code == 200 and exported.content.startswith(b"PK"))
    with ZipFile(io.BytesIO(exported.content)) as z:
        for name in z.namelist():
            E.fromstring(z.read(name))
        xml = z.read("xl/worksheets/sheet1.xml").decode()
        check("export snapshot not requery", data["generatedAt"] in xml)
        cells = [
            [
                c.find(".//{*}t").text if c.get("t") == "inlineStr" else c.find("{*}v").text
                for c in row
            ]
            for row in E.fromstring(xml).findall(".//{*}sheetData/{*}row")
        ]
        check(
            "export retains original status count",
            next(row[1] for row in cells if row and row[0] == "Công khai")
            == str(data["proposals"]["CONG_KHAI"]),
        )
        check("no student identity", f.email not in xml and f.password not in xml)
        check("no formulas", not E.fromstring(xml).findall(".//{*}f"))
        check(
            "workbook relationships",
            {
                "[Content_Types].xml",
                "_rels/.rels",
                "xl/workbook.xml",
                "xl/_rels/workbook.xml.rels",
                "xl/worksheets/sheet1.xml",
            }
            <= set(z.namelist()),
        )
    check(
        "tampered token",
        a.post(path + "/export", json={"token": "X" + public_token}).status_code == 409,
    )
    csrf = a.headers.pop("X-CSRF-Token")
    check("export CSRF", a.post(path + "/export", json={"token": public_token}).status_code == 403)
    a.headers["X-CSRF-Token"] = csrf
    check(
        "student export denied",
        s.post(path + "/export", json={"token": public_token}).status_code == 403,
    )
    with engine.begin() as cn:
        cn.execute(t("YeuThich").delete().where(t("YeuThich").c.maTaiKhoan == f.accounts[0]))
    removed = a.get(path, params=params).json()
    check("removed favorite not counted", removed["favorites"] == base["favorites"])
    with engine.begin() as cn:
        cn.execute(
            t("YeuThich")
            .insert()
            .values(
                maTaiKhoan=f.accounts[0], maMon=f.ids["MonAn"], ngayThem=dt.datetime(2020, 5, 2, 17)
            )
        )
    check(
        "readd belongs next VN day",
        a.get(path, params=params).json()["favorites"] == base["favorites"],
    )
    current = a.get(path)
    check(
        "default VN month", current.status_code == 200 and current.json()["first"].endswith("-01")
    )
    from backend.app.services.db_integrity import replace_recipe_version

    with engine.begin() as cn:
        newdish = cn.execute(
            t("MonAn").insert().values(trangThai="CONG_KHAI", ngayTao=auth.utcnow())
        ).inserted_primary_key[0]
        replace_recipe_version(
            cn,
            newdish,
            dict(
                tenMon=f.tag + " tie",
                loaiChayMan="MAN",
                huongDanCheBien="Nấu chín.",
                ngayTao=auth.utcnow(),
            ),
            [dict(maNguyenLieu=f.ids["NguyenLieu"], maDonVi=f.ids["gram"], soLuong=1)],
            [f.ids["DungCu"]],
            ["SANG"],
        )
        cn.execute(
            t("YeuThich")
            .update()
            .where(t("YeuThich").c.maTaiKhoan == f.accounts[0])
            .values(ngayThem=dt.datetime(2020, 5, 1, 12))
        )
        cn.execute(
            t("YeuThich")
            .insert()
            .values(maTaiKhoan=f.accounts[0], maMon=newdish, ngayThem=dt.datetime(2020, 5, 1, 12))
        )
    tied = a.get(path, params=params).json()["favorites"]
    relevant = [r["name"] for r in tied if r["name"] in {"[Test] Món mới", f.tag + " tie"}]
    check("favorite name tie ordering", len(relevant) == 2 and relevant == sorted(relevant))
    other_email = "admin2_" + f.email
    otherid = auth.register(engine, "Other report fixture", other_email, f.password)["maTaiKhoan"]
    f.accounts.append(otherid)
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == otherid)
            .values(vaiTro=auth.ADMIN)
        )
    other = client(other_email)
    check(
        "export bound to requesting admin",
        other.post(path + "/export", json={"token": public_token}).status_code == 403,
    )
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == aid)
            .values(vaiTro=auth.STUDENT)
        )
    check(
        "revoked admin cannot export",
        a.post(path + "/export", json={"token": public_token}).status_code == 403,
    )
finally:
    for c in clients:
        c.__exit__(None, None, None)
    f.cleanup()
    engine.dispose()
    Path("docs/04-testing/system-reports-api-results.json").write_text(
        json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8"
    )
print(f"{len(checks)} report API checks PASS")
