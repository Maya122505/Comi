"""One-time source correction of dish749; development, immutable versions, no DDL."""
import argparse
import copy
import hashlib
import json
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import sqlalchemy as sa

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.seed_student_recipe_batch import (  # noqa: E402
    backup,
    capture,
    development_engine,
    digest,
    dish_catalog,
    preserved,
    schema_hash,
    seed,
    t,
    test_batch,
)

OUT = ROOT / "docs/04-testing/legacy-recipe-749-correction"
INPUT = ROOT / "docs/05-data/legacy-recipe-749-correction.json"


def compose():
    items = {}
    for batch in ("01", "02", "03"):
        data = json.loads((ROOT / f"docs/05-data/student-recipes-batch-{batch}.json").read_text(encoding="utf8"))
        items.update({r["name"]:r for r in data["ingredients"]})

    def add(name, group, price, pack, url, product, factors=None, note=""):
        items[name] = dict(name=name, group=group, standard_unit="g", price_unit="kg",
            price=str((Decimal(price)/Decimal(pack)).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)),
            factors={"g":"1", "kg":"1000"} | (factors or {}),
            source=dict(product=product, price=price, pack_quantity=pack, pack_unit="kg", url=url),
            estimate_note=note)

    add("măng tây", "Rau củ quả và nấm", "95000", "1", "https://mocdiep.vn/mang-tay-loai-1.html",
        "Măng tây loại1", note="Trang bán niêm yết75.000–95.000đ/kg; chọn cận trên95.000 làm tham khảo, không giả là giá chốt/giá giao miềnTrung. Lượng sơ chế và giá mua chưa có hiệu suất hao hụt đo thực tế.")
    add("bắp hạt", "Rau củ quả và nấm", "36000", ".500", "https://www.lottemart.vn/vi-dda/product/bap-hat-choice-l-500g-8936065570481-p7791",
        "Bắp hạt Choice L500g", note="Bắp hạt100%, không dùng giá bắp nguyên lõi. Trang báo tạm hết hàng; chỉ giá tham khảo.")
    add("bột tẩm khô chiên giòn Aji-Quick", "Ngũ cốc và bột", "8400", ".042",
        "https://cooponline.vn/bot-tam-kho-chien-gion-aji-quick-goi-42g--s250100413", "Bột tẩm khô chiên giòn Aji-Quick42g",
        note="Đúng bột tẩm khô đã nêm, không thay bột bắp/bột chiên xù/bột pha nước. Nguồn không ghi cỡ gói: dự án chọn gói42g cho4người, 1/3trộn+2/3áo. Giá open trang8.400 khác snippet7.700; dùng trang sản phẩm.")
    add("mayonnaise", "Gia vị", "35500", ".260", "https://cooponline.vn/sot-mayonnaise-aji-mayo-chai-260g--s250100409",
        "Xốt Mayonnaise Aji-mayo nguyên bản260g", {"muỗng canh":"12"},
        "Ước lượng riêng mayonnaise12g/muỗng canh15ml; không g=ml. Chọn3muỗng cho4người để pha xốt tham khảo; có trứng/đậu nành trong thành phần sản phẩm, không mayonnaise chay.")
    add("tương cà", "Gia vị", "13500", ".270", "https://cooponline.vn/tuong-ca-cholimex-chai-nhua-270g--s250102434",
        "Tương cà Cholimex270g", {"muỗng canh":"18"},
        "Ước lượng riêng tương cà18g/muỗng canh15ml. Xốt chọn tỉ lệ thể tích3:1, không nói nguồn quy định khối lượng hay số muỗng này.")
    lines = [("thịt heo xay","50","g"),("đậu hũ","50","g"),("bí đỏ","12.5","g"),
             ("bắp hạt","12.5","g"),("măng tây","12.5","g"),
             ("bột tẩm khô chiên giòn Aji-Quick","10.5","g"),("dầu ăn","1","muỗng canh"),
             ("mayonnaise",".75","muỗng canh"),("tương cà",".25","muỗng canh")]
    instructions = (
        "1. Bóp nhuyễn đậu hũ, vắt bớt nước; bí đỏ gọt vỏ bỏ hạt, băm nhỏ cùng bắp và măng tây.\n"
        "2. Trộn thịt, đậu và rau củ với 1/3 lượng bột tẩm khô; để khoảng5phút.\n"
        "3. Vo viên nhỏ, ấn hơi dẹt; phủ phần bột còn lại. Làm nóng dầu trong chảo, chiên hai mặt tới chín hẳn, vàng đều; vớt để ráo.\n"
        "4. Pha mayonnaise với tương cà theo3phần:1phần để chấm; dùng nóng.\n\n"
        "Định lượng cho một người. Bột tham khảo10,5g/người (gói42g cho4người): trộn3,5g, áo7g. "
        "Dầu và lượng xốt là mức tham khảo của dự án; có thể điều chỉnh theo khẩu vị. "
        "Không gồm cơm hay rau trang trí tùy chọn.\n\n"
        "Nguồn tham khảo: https://monngonmoingay.com/dau-hu-thit-vien-rau-cu/"
    )
    recipe = dict(code="LEGACY-749",name="Đậu Hủ Thịt Viên Rau Củ",loaiMon="CHIEN_RAN",loaiChayMan="MAN",
        source_url="https://monngonmoingay.com/dau-hu-thit-vien-rau-cu/",source_servings=4,
        tools=["Chảo","Bếp"],meals=["TRUA","TOI"],instructions=instructions,
        ingredients=[dict(ingredient=n,quantity=q,unit=u) for n,q,u in lines])
    return dict(recipes=[recipe],ingredients=[items[n] for n,_,_ in lines],
        policy="BR-SUP-RECIPE-ESTIMATE-01", source_cache_sha256="3c51582cdd640522cd378a1757b4ae01875301de7e5460c9ce9b66c4620f2bd5",
        notes=["Bí đỏ dùng lại giá web19900/kg của hàng nguyên vỏ: chi phí12.5g là tham khảo chưa cộng hao hụt vỏ/hạt; không tuyên bố là giá ruột bí hoặc có hệ số yield đo thực tế.",
               "Không thêm cà rốt/đậu Hà Lan/nấm tùy chọn hoặc rau trang trí. Không thêm bột bắp/hành lá/muối/tiêu như bản cũ.",
               "Giữ định lượng chính200/4=50g; rau50/4=12.5g, không làm tròn lượng chính. Đậu200g là lượng trước vắt nước; không giả định tỷ lệ nước mất.",
               "Nguồn recipe live không mở được bằng web tool; dùng HTML cache đã kiểm tra hash, đọc đủ ingredient/prep/cook/serve/tips. Giá mới mở bằng web07/11/2026; không cam kết miềnTrung/còn hàng."])


def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["prepare","rehearse","apply"])
    mode=p.parse_args().mode
    if mode=="prepare":
        assert not INPUT.exists()
        INPUT.write_text(json.dumps(compose(),ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        print("Prepared; no SQL")
        return
    data=json.loads(INPUT.read_text(encoding="utf8"))
    fingerprint=hashlib.sha256(INPUT.read_bytes()).hexdigest()
    OUT.mkdir(parents=True,exist_ok=True)
    destination=OUT/(mode+".json")
    assert not destination.exists(), "Do not rerun receipts"
    engine=development_engine()
    try:
        with engine.connect() as cn:
            before=capture(cn)
            sh=schema_hash(cn)
            current=dish_catalog.detail(cn,749)
            assert current["maPhienBan"]==2051, "Unexpected current version"
        if mode=="apply":
            rehearsal=json.loads((OUT/"rehearse.json").read_text(encoding="utf8"))
            assert rehearsal["input_sha256"]==fingerprint
            assert rehearsal["before_hashes"]=={n:digest(v) for n,v in before.items()}
        bk=backup(engine) if mode=="apply" else None
        with engine.connect() as cn:
            tx=cn.begin()
            try:
                ids,changed,_,_=seed(cn,data|{"recipes":[]})
                units={r["kyHieu"]:r["maDonVi"] for r in cn.execute(sa.select(t("DonVi"))).mappings()}
                tools={r["tenDungCu"]:r["maDungCu"] for r in cn.execute(sa.select(t("DungCu"))).mappings()}
                r=data["recipes"][0]
                payload=dict(tenMon=r["name"],loaiMon=r["loaiMon"],loaiChayMan=r["loaiChayMan"],
                    huongDanCheBien=r["instructions"],expectedToken=current["token"],
                    dungCu=[tools[n] for n in r["tools"]],buaAn=r["meals"],
                    ingredients=[dict(maNguyenLieu=ids[x["ingredient"]],maDonVi=units[x["unit"]],soLuong=Decimal(x["quantity"])) for x in r["ingredients"]])
                saved=dish_catalog.save(cn,payload,749)
                result=dict(code=r["code"],name=r["name"],maMon=749,maPhienBan=saved["maPhienBan"],cost_one_person=saved["quote"]["tongDuKien"])
                checks=test_batch(cn,data,ids,[result],[payload])
                live=dish_catalog.detail(cn,749)
                assert live["loaiMon"]=="CHIEN_RAN" and live["dungCu"]==sorted([tools["Chảo"],tools["Bếp"]])
                assert len(live["ingredients"])==9
                expected=copy.deepcopy(before)
                next(v for v in expected["PhienBanMon"] if v["maPhienBan"]==2051)["trangThaiPhienBan"]="HET_HIEU_LUC"
                after=capture(cn)
                preservation=preserved(expected,after,changed)
                assert schema_hash(cn)==sh and len(before["MonAn"])==len(after["MonAn"])==50
                if mode=="apply":
                    tx.commit()
                else:
                    tx.rollback()
            finally:
                if tx.is_active:
                    tx.rollback()
        with engine.connect() as cn:
            final=capture(cn)
        assert all(digest(final[n])==digest((after if mode=="apply" else before)[n]) for n in before)
        receipt=dict(mode=mode,input_sha256=fingerprint,backup=bk,recipes=[result],checks=checks,
            ingredients=ids,changed_existing_ingredients=changed,preservation=preservation,
            schema_unchanged=True,rollback_verified=True,previous_version=2051,
            before_hashes={n:digest(v) for n,v in before.items()},after_hashes={n:digest(v) for n,v in final.items()})
        destination.write_text(json.dumps(receipt,ensure_ascii=False,indent=2,default=str)+"\n",encoding="utf8")
        print(json.dumps(dict(mode=mode,checks=len(checks),recipe=result),ensure_ascii=True))
    finally:
        engine.dispose()


if __name__=="__main__":
    main()
