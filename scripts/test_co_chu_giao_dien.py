"""Chụp màn hình thật và đo chữ; API fixture, không đọc/ghi SQL."""

import argparse
import json
from pathlib import Path

from test_refactor_giao_dien import kiem_tra

GOC = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--moc", choices=["truoc", "sau"], required=True)
parser.add_argument("--rong", nargs="+", type=int, default=[390, 1440])
args = parser.parse_args()
thu_muc = GOC / "docs/04-testing/co-chu-20261204" / args.moc
thu_muc.mkdir(parents=True, exist_ok=True)
ket_qua = {}


def quan_sat(page, rong, vai_tro, trang):
    ten = f"{rong}-{vai_tro.lower()}-{trang.replace('/', '-').replace('?', '-').replace('=', '-')}"
    page.evaluate("document.fonts.ready")
    page.evaluate("window.scrollTo(0, 0)")
    page.screenshot(path=str(thu_muc / f"{ten}.png"), full_page=True)
    du_lieu = page.evaluate("""() => {
      const chu = [...document.querySelectorAll('body *')].filter(el => {
        if (el.closest('svg, option, script, style, [hidden]')) return false;
        const r = el.getBoundingClientRect(), s = getComputedStyle(el);
        return r.width && r.height && s.visibility !== 'hidden' &&
          [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
      }).map(el => {
        const s = getComputedStyle(el);
        return {tag: el.tagName, css: el.className, id: el.id,
          text: [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim().slice(0,100),
          size: parseFloat(s.fontSize), line: s.lineHeight, color: s.color};
      });
      const cat_chu = [...document.querySelectorAll('button, label, .budget-label, .custom-select-label')].filter(el => {
        const r = el.getBoundingClientRect();
        return r.width && r.height && el.clientWidth && el.scrollWidth > el.clientWidth + 2;
      }).map(el => ({css: el.className, text: el.textContent.trim(), width: el.clientWidth, content: el.scrollWidth}));
      return {chu, cat_chu, overflow: document.documentElement.scrollWidth > innerWidth};
    }""")
    ket_qua[ten] = du_lieu
    # Ghi ngay để giữ bằng chứng nếu gặp lỗi ở màn tiếp theo.
    (thu_muc / "ket-qua.json").write_text(
        json.dumps(ket_qua, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if args.moc == "sau":
        assert not du_lieu["cat_chu"], (ten, du_lieu["cat_chu"])
        assert not du_lieu["overflow"], ten
        assert all(x["size"] == 0 or x["size"] >= 14 for x in du_lieu["chu"]), ten
        # PNG lưu chiều rộng ở byte 16–19; không chỉ dựa vào thanh cuộn HTML.
        assert int.from_bytes((thu_muc / f"{ten}.png").read_bytes()[16:20], "big") <= rong, ten


kiem_tra(tuple(args.rong), quan_sat)
print(
    json.dumps(
        {
            "screens": len(ket_qua),
            "small_text": sum(sum(0 < x["size"] < 14 for x in s["chu"]) for s in ket_qua.values()),
            "api": "fixture",
            "sql_writes": 0,
        }
    )
)
