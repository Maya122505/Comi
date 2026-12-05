"""Real Edge check of shared recipe rendering; synthetic UI-only data, no DB writes."""

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
out = ROOT / "docs/04-testing/recipe-reference-note"
out.mkdir(parents=True, exist_ok=True)
checks = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    # Intercept only a synthetic document; real CSS/modules still load from the app.
    page.route("**/__recipe-note-fixture", lambda route: route.fulfill(content_type="text/html", body='<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/css/dung_chung/khung_ung_dung.css?v=20261204-oop-v1"><link rel="stylesheet" href="/css/sinh_vien/giao_dien.css?v=20261204-oop-v1"></head><body data-role="student"></body></html>'))
    page.goto("http://127.0.0.1:8000/__recipe-note-fixture")
    page.wait_for_function("document.styleSheets.length === 2")
    for width in [320, 390, 768, 1440]:
        page.set_viewport_size({"width": width, "height": 900})
        for size in [3, 80]:
            result = page.evaluate("""async ({size}) => {
              const {sap_xep_hop_thoai, hien_noi_dung_cong_thuc} = await import('/js/dung_chung/hop_thoai/noi_dung.js?v=20261204-oop-v1');
              document.querySelector('dialog')?.remove();
              const d = document.createElement('dialog'); d.className='profile-dialog recipe-dialog';
              d.innerHTML='<h2>Chi tiết công thức</h2><div class="recipe-body"></div><button type="button">Đóng</button>';
              document.body.append(d); sap_xep_hop_thoai(d, {size:'wide'});
              const panel=d.querySelector('.recipe-body');
              hien_noi_dung_cong_thuc(panel, {tenMon:'Công thức kiểm thử giao diện',loaiChayMan:'MAN',ingredients:Array.from({length:size},(_,i)=>({tenNguyenLieu:'Nguyên liệu kiểm thử '+i,soLuong:'0.083',donVi:'muỗng cà phê'})),tools:['Nồi','Bếp'],huongDanCheBien:'Hướng dẫn kiểm thử. '.repeat(size)});
              hien_noi_dung_cong_thuc(panel, {tenMon:'Công thức kiểm thử giao diện',loaiChayMan:'MAN',ingredients:Array.from({length:size},(_,i)=>({tenNguyenLieu:'Nguyên liệu kiểm thử '+i,soLuong:'0.083',donVi:'muỗng cà phê'})),tools:['Nồi','Bếp'],huongDanCheBien:'Hướng dẫn kiểm thử. '.repeat(size)});
              d.showModal(); const body=d.querySelector('.student-dialog-body'); body.scrollTop=body.scrollHeight;
              await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
              const note=panel.querySelector('.recipe-reference-note');const n=note.getBoundingClientRect();const b=body.getBoundingClientRect();
              return {count:panel.querySelectorAll('.recipe-reference-note').length,text:note.textContent,last:panel.lastElementChild===note,wrap:note.scrollWidth<=note.clientWidth+1,bodyFits:body.scrollWidth<=body.clientWidth+1,noteReachable:n.bottom<=b.bottom+1&&n.top>=b.top-1,dialogFits:d.getBoundingClientRect().right<=innerWidth+1&&d.getBoundingClientRect().bottom<=innerHeight+1};
            }""", {"size": size})
            assert result["count"] == 1
            assert result["text"] == "Công thức và lượng gia vị mang tính tham khảo; bạn có thể nêm nếm theo khẩu vị của mình."
            assert all(result[k] for k in ["last", "wrap", "bodyFits", "noteReachable", "dialogFits"]), result
            checks.append({"width": width, "ingredient_count": size, "result": result})
        if width in [390, 1440]:
            page.screenshot(path=str(out / f"reference-note-{width}.png"))
    assert not errors, errors
    browser.close()
(out / "results.json").write_text(json.dumps({"status": "PASS", "scenarios": checks, "js_errors": errors, "database_writes": 0}, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
print(f"PASS {len(checks)} real Edge scenarios; 0 JS errors; 0 DB writes")
