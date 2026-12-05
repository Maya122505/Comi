"""Kiểm tra SPA thật với API fixture cô lập; không đọc/ghi Database."""

import datetime as dt
import json
import mimetypes
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

GOC = Path(__file__).resolve().parents[1]
KET_QUA = GOC / "docs/04-testing/refactor-20261203"
KET_QUA.mkdir(parents=True, exist_ok=True)
HOM_NAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date()
DAU_TUAN = HOM_NAY - dt.timedelta(days=HOM_NAY.weekday())
HO_SO = dict(
    complete=True,
    nganSachTuan="700000",
    soNguoiAn=2,
    cheDoAn="AN_MAN",
    dungCu=[dict(maDungCu=1, tenDungCu="Nồi")],
    ngayAnChay=[],
    ngayKhongAnChay=[],
    diUng=[],
    khongMuonAn=[],
)
THONG_TIN = dict(
    groups=[dict(maNhom=1, tenNhom="Rau củ")],
    units=[dict(maDonVi=1, kyHieu="g"), dict(maDonVi=2, kyHieu="bó")],
)
NGUYEN_LIEU = dict(
    maNguyenLieu="NL1",
    tenNguyenLieu="Rau thử nghiệm",
    maNhom=1,
    maDonViChuan=1,
    maDonViTinhGia=1,
    giaThamChieu="1000",
    trangThai="DANG_SU_DUNG",
    tenNhom="Rau củ",
    kyHieu="g",
    factors=[dict(maDonVi=1, heSoQuyDoi="1")],
)
DANH_MUC = dict(tools=HO_SO["dungCu"], ingredients=[NGUYEN_LIEU], units=THONG_TIN["units"])
DOT_MUA = dict(
    maDotMua=1,
    tenDot="Đợt mua đầu tuần",
    ngayMuaThucTe=HOM_NAY.isoformat(),
    tongThucChi="105000",
    tongDuToan="120000",
    tongCanChiDuKien="120000",
    meals=[dict(maBuaAn=1, date=HOM_NAY.isoformat(), loaiBua="TRUA")],
    ingredients=[
        dict(
            maNguyenLieu="NL1",
            displayLabel="Rau cải xanh (500 g)",
            group=dict(id=1, name="Rau củ"),
            thanhTienDuKien="120000",
            daCoSan=False,
            daMua=False,
            trongTuLanh=False,
            sources=[
                dict(
                    ngayAn=HOM_NAY.isoformat(),
                    loaiBua="TRUA",
                    tenMon="Rau cải luộc",
                    soLuongChot="500",
                    kyHieuDonViChot="g",
                    thanhTienChot="120000",
                )
            ],
        )
    ],
    total=1,
    done=0,
    available=0,
    needed=1,
)
CAC_CA = []


def kiem_tra(rong_man_hinh=(390, 1440), quan_sat=None):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        for rong in rong_man_hinh:
            for vai_tro in ("KHACH", "SINH_VIEN", "QUAN_TRI_VIEN"):
                context = browser.new_context(viewport=dict(width=rong, height=900))
                page = context.new_page()
                page.set_default_timeout(8000)
                loi = []
                yeu_cau_la = []
                ghi = []
                page.on("pageerror", lambda error: loi.append(str(error)))

                def xu_ly(route):
                    duong_dan = urlsplit(route.request.url).path
                    if not duong_dan.startswith("/api/"):
                        tep = GOC / "frontend" / (duong_dan.lstrip("/") or "index.html")
                        if not tep.is_file():
                            if tep.suffix in (".js", ".css"):
                                loi.append("Missing static " + duong_dan)
                            return route.fulfill(status=404)
                        mime = (
                            {
                                ".js": "application/javascript",
                                ".css": "text/css",
                                ".html": "text/html",
                            }.get(tep.suffix)
                            or mimetypes.guess_type(tep.name)[0]
                            or "application/octet-stream"
                        )
                        return route.fulfill(path=tep, content_type=mime)
                    if duong_dan == "/api/auth/me":
                        if vai_tro == "KHACH":
                            return route.fulfill(
                                status=401, json={"error": {"message": "Login required"}}
                            )
                        return route.fulfill(
                            json=dict(
                                account=dict(
                                    maTaiKhoan=123,
                                    hoTen="Fixture",
                                    email="fixture@example.test",
                                    vaiTro=vai_tro,
                                ),
                                csrfToken="fixture",
                                destination="home" if vai_tro == "SINH_VIEN" else "admin",
                                expiresAt=(
                                    dt.datetime.now(dt.UTC) + dt.timedelta(hours=1)
                                ).isoformat(),
                            )
                        )
                    if route.request.method != "GET":
                        ghi.append(
                            dict(
                                path=duong_dan,
                                method=route.request.method,
                                body=route.request.post_data_json,
                            )
                        )
                        if duong_dan == "/api/feedback":
                            return route.fulfill(json={"review": route.request.post_data_json})
                        if duong_dan == "/api/admin/ingredients":
                            return route.fulfill(json=NGUYEN_LIEU)
                        if duong_dan in (
                            "/api/proposals/quote",
                            "/api/admin/quote",
                            "/api/admin/dishes/quote",
                        ):
                            return route.fulfill(
                                json=dict(
                                    complete=False, lines=[], tongDuKien=None, tongCaCongThuc=None
                                )
                            )
                    du_lieu = {
                        "/api/health": dict(status="ok", database="not_checked"),
                        "/api/profile": HO_SO,
                        "/api/pantry": dict(items=[NGUYEN_LIEU]),
                        "/api/favorites": dict(favorites=[]),
                        "/api/notifications": [],
                        "/api/feedback": dict(review=dict(soSao=4, noiDung="Đánh giá fixture")),
                        "/api/admin/feedback": dict(
                            items=[
                                dict(
                                    soSao=4,
                                    noiDung="Đánh giá fixture",
                                    ngayCapNhat="2026-12-03T01:00:00Z",
                                )
                            ],
                            nextOffset=None,
                        ),
                        "/api/menus/week": dict(
                            start=DAU_TUAN.isoformat(),
                            end=(DAU_TUAN + dt.timedelta(days=6)).isoformat(),
                            plan=None,
                            days=[],
                        ),
                        "/api/shopping/week": dict(
                            start=DAU_TUAN.isoformat(),
                            end=(DAU_TUAN + dt.timedelta(days=6)).isoformat(),
                            plan=dict(maThucDon=1, nganSachChot="840000"),
                            batches=[DOT_MUA],
                            unallocatedMeals=[],
                            eatOutTotal="85000",
                        ),
                        "/api/shopping/batches/1": DOT_MUA,
                        "/api/statistics/week": dict(
                            mode="week",
                            start=DAU_TUAN.isoformat(),
                            end=(DAU_TUAN + dt.timedelta(days=6)).isoformat(),
                            plan=dict(maThucDon=1, nganSachChot="840000", tongDuToan="350000"),
                            totalBatches=1,
                            recordedBatches=1,
                            batches=[DOT_MUA],
                            eatOutMeals=[
                                dict(
                                    ngayAn=HOM_NAY.isoformat(),
                                    loaiBua="TOI",
                                    chiPhi="85000",
                                    ghiChu="Bữa ăn thử nghiệm",
                                )
                            ],
                            tongThucChi="105000",
                            tongAnNgoai="85000",
                        ),
                        "/api/catalog/dishes": dict(
                            items=[], page=1, pageSize=21, total=0, totalPages=1, hasMore=False
                        ),
                        "/api/catalog/ingredients": [NGUYEN_LIEU],
                        "/api/catalog/tools": HO_SO["dungCu"],
                        "/api/proposals/options": DANH_MUC,
                        "/api/proposals": [],
                        "/api/admin/options": DANH_MUC,
                        "/api/admin/proposals": [],
                        "/api/admin/ingredients/meta": THONG_TIN,
                        "/api/admin/ingredients": [NGUYEN_LIEU],
                        "/api/admin/dishes": [],
                        "/api/admin/reports": dict(
                            generatedAt="2026-12-03T01:00:00Z",
                            proposals={},
                            students=1,
                            commercial=dict(
                                chartSeries=[dict(label="12/2026", gmv=700000, plans=1)]
                            ),
                        ),
                        "/api/calendar/week": dict(
                            start=DAU_TUAN.isoformat(),
                            days=[
                                dict(date=(DAU_TUAN + dt.timedelta(days=i)).isoformat(), lunar=None)
                                for i in range(7)
                            ],
                        ),
                    }
                    if duong_dan not in du_lieu:
                        yeu_cau_la.append(duong_dan)
                        return route.fulfill(
                            status=500, json={"error": {"message": "Thiếu fixture"}}
                        )
                    return route.fulfill(json=du_lieu[duong_dan])

                context.route("**/*", xu_ly)

                def vao(trang, selector):
                    # localhost là secure context để crypto.randomUUID hoạt động như HTTPS production.
                    page.goto("http://127.0.0.1:8129/#/" + trang, wait_until="networkidle")
                    assert not loi, (trang, loi)
                    assert not yeu_cau_la, (trang, yeu_cau_la)
                    expect(page.locator(selector).first).to_be_visible()
                    if trang == "statistics":
                        expect(page.locator(".stats-week-total").first).to_be_visible()
                    if trang == "shopping":
                        expect(page.locator(".shopping-ingredient").first).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                        trang
                    )
                    CAC_CA.append(dict(width=rong, role=vai_tro, page=trang, passed=True))
                    if quan_sat:
                        quan_sat(page, rong, vai_tro, trang)

                if vai_tro == "KHACH":
                    vao("home", "#auth-form")
                    vao("register", "[name=confirmPassword]")
                elif vai_tro == "SINH_VIEN":
                    for trang, selector in [
                        ("home", "#home-budget"),
                        ("shopping", "#shopping-week"),
                        ("menu", "#menus"),
                        ("statistics", "#statistics"),
                        ("profile", "#profile-editor"),
                        ("pantry", "#pantry-saved-count"),
                        ("settings", ".page-heading"),
                        ("dishes", "#student-catalog-status"),
                        ("feedback", "#app-feedback-form"),
                        ("about", ".page-heading"),
                    ]:
                        vao(trang, selector)
                    vao("feedback", "#app-feedback-form")
                    page.locator("[name=noiDung]").fill("Đánh giá sau refactor")
                    page.locator("#app-feedback-form button[type=submit]").click()
                    expect(page.locator("#app-feedback-form [role=status]")).to_contain_text(
                        "Đã lưu"
                    )
                    assert ghi[-1]["body"] == dict(soSao=4, noiDung="Đánh giá sau refactor")
                    vao("dishes", "#proposal-open")
                    page.locator("#proposal-open").click()
                    expect(page.locator("[name=tenMon]")).to_be_visible()
                    page.locator("[name=tenMon]").fill("Bản nháp fixture")
                    assert not loi, loi
                    assert page.evaluate(
                        "Object.entries(sessionStorage).some(([k,v])=>k.endsWith(':proposal-editor')&&v.includes('Bản nháp fixture'))"
                    ), page.evaluate("({...sessionStorage})")
                    page.reload(wait_until="networkidle")
                    expect(page.locator("[name=tenMon]")).to_have_value("Bản nháp fixture")
                    if quan_sat:
                        quan_sat(page, rong, vai_tro, "de-xuat-mon")
                    page.evaluate("sessionStorage.clear()")
                    vao("menu?open=plan", ".planning-mode-switch")
                    page.get_by_role("button", name="Lập theo từng bữa", exact=True).click()
                    expect(page.locator("#planning-days")).to_be_visible()
                    assert page.locator("#planning-days > section").count() == 7
                    if quan_sat:
                        quan_sat(page, rong, vai_tro, "lap-theo-tung-bua")
                    page.screenshot(path=str(KET_QUA / f"lap-thuc-don-{rong}.png"), full_page=True)
                else:
                    for trang, selector in [
                        ("admin", ".admin-report-card"),
                        ("admin/proposals", ".moderation-excel-toolbar"),
                        ("admin/dishes", "#dish-create"),
                        ("admin/ingredients", "#ingredient-create"),
                        ("admin/feedback", ".feedback-item"),
                    ]:
                        vao(trang, selector)
                    vao("admin/ingredients", "#ingredient-create")
                    page.locator("#ingredient-create").click()
                    expect(page.locator("#ingredient-editor form")).to_be_visible()
                    if quan_sat:
                        quan_sat(page, rong, vai_tro, "them-nguyen-lieu")
                    page.locator("[name=tenNguyenLieu]").fill("Nguyên liệu fixture")
                    page.locator("[name=giaThamChieu]").fill("1000")
                    page.locator("#ingredient-editor button.auth-primary").click()
                    page.wait_for_timeout(200)
                    assert any(
                        x["path"] == "/api/admin/ingredients"
                        and x["body"]["tenNguyenLieu"] == "Nguyên liệu fixture"
                        for x in ghi
                    ), ghi
                    vao("admin/dishes", "#dish-create")
                    page.locator("#dish-create").click()
                    expect(page.locator("[name=tenMon]")).to_be_visible()
                    if quan_sat:
                        quan_sat(page, rong, vai_tro, "them-mon-an")
                    page.screenshot(
                        path=str(KET_QUA / f"mon-an-quan-tri-{rong}.png"), full_page=True
                    )
                assert not loi, loi
                assert not yeu_cau_la, yeu_cau_la
                context.close()
                print(f"PASS {vai_tro} {rong}", flush=True)
        browser.close()
    (KET_QUA / "giao-dien.json").write_text(
        json.dumps(dict(cases=CAC_CA, api="fixture", sql_writes=0), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    kiem_tra()
