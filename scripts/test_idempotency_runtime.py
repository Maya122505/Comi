"""Durable retries on real SQL, owner isolation, restart and notification read rules."""

import concurrent.futures
import json
import subprocess
import sys
import uuid
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlalchemy as sa
from fastapi.testclient import TestClient
from menu_fixture import MenuFixture, t

from backend.app.development_db import development_engine
from backend.app.main import create_app
from backend.app.services import auth, proposals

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
        r = c.post("/api/auth/login", json={"email": email, "password": f.password})
        assert r.status_code == 200, r.text
        c.headers["X-CSRF-Token"] = r.json()["csrfToken"]
    return c


def count(owner):
    with engine.connect() as cn:
        return cn.scalar(
            sa.select(sa.func.count())
            .select_from(t("DeXuatMon"))
            .where(t("DeXuatMon").c.maNguoiGui == owner)
        )


try:
    f.create()
    s = client(f.email)
    body = dict(
        tenMon=f.tag + " retry",
        loaiChayMan="MAN",
        huongDanCheBien="Nấu chín.",
        buaAn=["SANG"],
        dungCu=[f.ids["DungCu"]],
        ingredients=[dict(maNguyenLieu=f.ids["NguyenLieu"], maDonVi=f.ids["gram"], soLuong="50")],
    )
    check("key required", s.post("/api/proposals", json=body).status_code == 422)
    key = str(uuid.uuid4())
    payload = body | {"clientRequestId": key}
    first = s.post("/api/proposals", json=payload)
    check("first creates201", first.status_code == 201 and first.json()["replayed"] is False)
    identity = first.json()["maDeXuat"]
    second = s.post("/api/proposals", json=payload)
    check(
        "lost response retry returns same ID",
        second.status_code == 200
        and second.json()["maDeXuat"] == identity
        and second.json()["replayed"],
    )
    check("replay quote not recreated", second.json()["quote"] is None)
    check("one proposal after retry", count(f.accounts[0]) == 1)
    equivalent = payload | {"ingredients": [body["ingredients"][0] | {"soLuong": "50.000"}]}
    check("decimal canonical stable", s.post("/api/proposals", json=equivalent).status_code == 200)
    changed = s.post("/api/proposals", json=payload | {"tenMon": body["tenMon"] + " changed"})
    check("same key different content409", changed.status_code == 409 and count(f.accounts[0]) == 1)
    b = client(f.email)
    race = body | {"clientRequestId": str(uuid.uuid4())}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(c.post, "/api/proposals", json=race) for c in [s, b]]
        results = [x.result(timeout=30) for x in futures]
    check(
        "concurrent retry one create one replay",
        sorted(r.status_code for r in results) == [200, 201]
        and len({r.json()["maDeXuat"] for r in results}) == 1,
    )
    new = s.post("/api/proposals", json=body | {"clientRequestId": str(uuid.uuid4())})
    check("explicit different key same content allowed", new.status_code == 201)
    with engine.begin() as cn:
        cn.execute(
            t("NguyenLieu")
            .update()
            .where(t("NguyenLieu").c.maNguyenLieu == f.ids["NguyenLieu"])
            .values(trangThai="NGUNG_SU_DUNG", giaThamChieu=None)
        )
        cn.execute(
            t("DeXuatMon")
            .update()
            .where(t("DeXuatMon").c.maDeXuat == identity)
            .values(trangThaiDuyet="TU_CHOI", lyDoTuChoi="Fixture processed.")
        )
    replay = s.post("/api/proposals", json=payload)
    check(
        "processed and changed catalog still replays",
        replay.status_code == 200
        and replay.json()["trangThai"] == "TU_CHOI"
        and replay.json()["quote"] is None,
    )
    code = """import json,sys
from fastapi.testclient import TestClient
from backend.app.main import create_app
d=json.load(sys.stdin)
with TestClient(create_app(),raise_server_exceptions=False) as c:
 r=c.post('/api/auth/login',json={'email':d['email'],'password':d['password']})
 c.headers['X-CSRF-Token']=r.json()['csrfToken']
 r=c.post('/api/proposals',json=d['payload'])
 print(json.dumps({'status':r.status_code,'id':r.json().get('maDeXuat')}))
"""
    child = subprocess.run(
        [sys.executable, "-X", "utf8", "-c", code],
        input=json.dumps(dict(email=f.email, password=f.password, payload=payload)),
        text=True,
        capture_output=True,
        timeout=45,
    )
    check(
        "separate process durable receipt",
        child.returncode == 0 and json.loads(child.stdout) == {"status": 200, "id": identity},
    )
    with engine.begin() as cn:
        cn.execute(
            t("NguyenLieu")
            .update()
            .where(t("NguyenLieu").c.maNguyenLieu == f.ids["NguyenLieu"])
            .values(trangThai="DANG_SU_DUNG", giaThamChieu=99999)
        )
    rollbackkey = str(uuid.uuid4())
    real = proposals.submit

    def fail(*args, **kwargs):
        real(*args, **kwargs)
        raise RuntimeError("fixture after complete proposal insertion")

    before = count(f.accounts[0])
    with patch("backend.app.services.proposals.submit", side_effect=fail):
        check(
            "injected write fails",
            s.post("/api/proposals", json=body | {"clientRequestId": rollbackkey}).status_code
            == 500,
        )
    check("rollback leaves no proposal", count(f.accounts[0]) == before)
    check(
        "retry rollback key creates normally",
        s.post("/api/proposals", json=body | {"clientRequestId": rollbackkey}).status_code == 201,
    )
    otheremail = "other_" + f.email
    otherid = auth.register(engine, "Other idempotency fixture", otheremail, f.password)[
        "maTaiKhoan"
    ]
    f.accounts.append(otherid)
    other = client(otheremail)
    check(
        "other owner same key independent",
        other.post("/api/proposals", json=payload).status_code == 201,
    )
    with engine.begin() as cn:
        notification = cn.execute(
            t("ThongBao")
            .insert()
            .values(
                maTaiKhoan=f.accounts[0],
                maDeXuat=identity,
                noiDung="[Test] Kết quả.",
                ngayTao=auth.utcnow(),
                daDoc=False,
            )
        ).inserted_primary_key[0]
    check(
        "GET does not mark read",
        next(r for r in s.get("/api/notifications").json() if r["maThongBao"] == notification)[
            "daDoc"
        ]
        is False,
    )
    check(
        "other account read404",
        other.post(f"/api/notifications/{notification}/read").status_code == 404,
    )
    csrf = s.headers.pop("X-CSRF-Token")
    check("read requiresCSRF", s.post(f"/api/notifications/{notification}/read").status_code == 403)
    s.headers["X-CSRF-Token"] = csrf
    check(
        "explicit read succeeds", s.post(f"/api/notifications/{notification}/read").json()["daDoc"]
    )
    check(
        "read retry idempotent",
        s.post(f"/api/notifications/{notification}/read").status_code == 200,
    )
    check(
        "GET now reflects read",
        next(r for r in s.get("/api/notifications").json() if r["maThongBao"] == notification)[
            "daDoc"
        ],
    )
    csrf = s.headers.pop("X-CSRF-Token")
    check("replay requires CSRF", s.post("/api/proposals", json=payload).status_code == 403)
    s.headers["X-CSRF-Token"] = csrf
    check(
        "anonymous cannot replay", client().post("/api/proposals", json=payload).status_code == 401
    )
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == otherid)
            .values(vaiTro=auth.ADMIN)
        )
    check(
        "admin cannot replay student submission",
        other.post("/api/proposals", json=payload).status_code == 403,
    )
    s.post("/api/auth/logout")
    check(
        "revoked session cannot replay", s.post("/api/proposals", json=payload).status_code == 401
    )
finally:
    for c in clients:
        c.__exit__(None, None, None)
    f.cleanup()
    engine.dispose()
    Path("docs/04-testing/idempotency-runtime-results.json").write_text(
        json.dumps(checks, indent=2), encoding="utf-8"
    )
print(f"{len(checks)} idempotency/notification runtime checks PASS")
