"""Compose reviewed student recipes and explicit estimates; no database access."""

import hashlib
import json
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = Decimal


def build():
    products = {}
    for suffix in ["", "-supplement"]:
        ledger = json.loads((ROOT / f"docs/05-data/student-batch-prices-20261106{suffix}.json").read_text(encoding="utf8"))
        for receipt in ledger["receipts"]:
            raw = (ROOT / ".tmp/student-batch-prices-20261106" / (receipt["sha256"] + ".html")).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == receipt["sha256"]
            page = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', raw.decode(), re.S)[1])
            for p in page["props"]["pageProps"]["serverProducts"]:
                products[str(p["sku"])] = {
                    "name": p["name"], "price": str(p["price"]["latestPrice"]),
                    "url": "https://cooponline.vn" + p["link"]["as"]["pathname"],
                    "stock": p.get("stockQuantity"), "receipt": receipt,
                }
    old = json.loads((ROOT / "docs/05-data/recipe-reviewed-price-bindings-20261106.json").read_text(encoding="utf8"))
    refs = {r["ingredient_reference"]: r for r in old["mappings"]}
    ingredients = []

    def ing(name, group, sku, pack, unit="g", factors=None, note="", reference=None):
        if reference:
            p = refs[reference]
            evidence = {"name": p["source_product"], "price": p["source_price_vnd"], "url": p["source_product_url"], "stock": p["stock_quantity_at_fetch"]}
        else:
            evidence = products[sku]
        assert D(evidence["price"]) > 0
        # Standard g stays unchanged for existing records. Density is explicit,
        # ingredient-specific, approximate, and never inferred from g == ml.
        factors = {"g": "1", "kg": "1000"} | (factors or {})
        price_factor = D(factors[unit]) * D(pack)
        price_per_unit = (D(evidence["price"]) / D(pack)).quantize(D(".01"), rounding=ROUND_HALF_UP)
        ingredients.append(dict(name=name, group=group, standard_unit="g", price_unit=unit,
                                price=str(price_per_unit), factors=factors,
                                source={"sku": sku, "product": evidence["name"], "price": evidence["price"], "pack_quantity": pack, "pack_unit": unit, "url": evidence["url"], "stock": evidence["stock"]},
                                estimate_note=note, source_pack_in_standard_units=str(price_factor)))

    ing("bắp cải", "Rau củ quả và nấm", "250106447", "1", "kg", note="Catalog bắp cải được ghép bắp cải trắng; lượng mua trước bỏ bẹ/lõi.")
    ing("gừng", "Rau củ quả và nấm", "250106526", "1", "kg", note="Một đốt cho cả công thức luộc chọn tham khảo 6g; chia 3, không áp chung cho củ khác.")
    ing("muối", "Gia vị", "250102418", "1", "kg", {"muỗng cà phê": "6"}, "Ước lượng riêng muối: một muỗng cà phê 6g, không áp cho bột ngọt.")
    ing("bột ngọt", "Gia vị", "250100877", "0.390", "kg", {"muỗng cà phê": "4"}, "Ước lượng riêng bột ngọt: muỗng cà phê 4g.")
    ing("đậu phộng", "Đậu và hạt", "250104304", "0.5", "kg", note="Hạt lạc sống không vỏ cứng; không dùng giá lạc rang thành phẩm.")
    ing("dầu ăn", "Gia vị", "250101060", "5", "l", {"ml": ".92", "l": "920", "muỗng canh": "13.8", "muỗng cà phê": "4.6"}, "Dầu nành: ước lượng 0,92g/ml; muỗng canh15ml/cà phê5ml. Không coi dầu là nước.")
    ing("đậu hũ", "Đậu và hạt", "250104588", ".5", "kg", {"miếng": "100"}, "Chọn đậu phụ trắng đặc để rán. Một bìa/miếng tham khảo100g; kích cỡ thực tế khác nhau, ghi rõ trong công thức.")
    ing("nước tương", "Gia vị", "250110767", ".3", "l", {"ml": "1.15", "l": "1150", "muỗng canh": "17.25", "muỗng cà phê": "5.75"}, "Nước tương Maggi: tham khảo1,15g/ml. Nhãn bán lẻ ghi chay/mặn dùng được, có đậu nành/lúa mì; không tuyên bố không dị ứng.")
    ing("nước mắm", "Gia vị", "250100637", ".5", "l", {"ml": "1.2", "l": "1200", "muỗng canh": "18", "muỗng cà phê": "6"}, "Nước mắm cá, không CHAY; mật độ tham khảo1,2g/ml, không gán cho nước tương hoặc nước lọc.")
    ing("tỏi", "Gia vị", refs["Tỏi củ"]["sku"], "1", "kg", {"tép": "5"}, "Một tép quy về5g tỏi mua có vỏ để dự toán, ước lượng dự án; không khẳng định mọi tép bằng nhau.", "Tỏi củ")
    ing("chanh", "Rau củ quả và nấm", "250106844", "1", "kg", {"quả": "60"}, "Chanh không hạt một quả tham khảo60g nguyên quả; dự toán mua quả, không gán60ml nước cốt.")
    ing("ớt hiểm", "Rau củ quả và nấm", "250108456", "1", "kg", {"quả": "5"}, "Một quả ớt nhỏ tham khảo5g; lượng cay có thể chỉnh.")
    ing("hành lá", "Rau củ quả và nấm", refs["Hành lá"]["sku"], ".1", "kg", note="Lượng vài nhánh chuẩn hóa tham khảo bằng gram, không đoán số nhánh cố định.", reference="Hành lá")
    ing("hạt nêm thịt heo", "Gia vị", "250100561", "1.2", "kg", {"muỗng cà phê": "4", "muỗng canh": "12"}, "Hạt nêm chứa heo, không CHAY; muỗng cà phê4g tham khảo.")
    ing("dầu hào", "Gia vị", "250102498", ".350", "kg", {"muỗng canh": "18"}, "Dầu hào thường, không phiên bản chay; muỗng canh18g là ước lượng riêng.")
    ing("tiêu", "Gia vị", "250104331", ".050", "kg", {"muỗng cà phê": "2.3"}, "Tiêu xay muỗng cà phê tham khảo2,3g, không dùng cùng hệ số với muối.")
    ing("đường", "Gia vị", "250514028", "1", "kg", {"muỗng canh": "12.5", "muỗng cà phê": "4.2"}, "Đường kính: lượng muỗng tham khảo riêng.")
    ing("thịt vai heo", "Thịt và sản phẩm thịt", refs["Thịt vai heo"]["sku"], "1", "kg", note="Chọn đúng nhánh nạc vai mà nguồn kho tiêu cho phép, không tính theo giá nạc thăn.", reference="Thịt vai heo")
    # Hành khô reference is external live web evidence, deliberately separate
    # from public Co.op SKUs and never presented as a Co.op receipt.
    ingredients.append(dict(name="hành tím", group="Gia vị", standard_unit="g", price_unit="kg", price="93000.00", factors={"g":"1","kg":"1000","củ":"10"}, source={"sku":"8938509616595", "product":"Hành Tím Phan Rang 300G", "price":"27900", "pack_quantity":".3", "pack_unit":"kg", "url":"https://www.lottemart.vn/vi-nsg/product/hanh-tim-phan-rang-300g-8938509616595-p228969", "stock":None}, estimate_note="Nguồn web27.900đ/300g; một củ tham khảo10g theo BR ước lượng. Không lấy hành tím449.000đ/kg hết hàng.", source_pack_in_standard_units="300"))
    ing("bí đỏ", "Rau củ quả và nấm", refs["Bí đỏ tròn"]["sku"], "1", "kg", note="Bí đỏ tròn tính lượng mua nguyên vỏ/hạt; gọt khi nấu, không đổi thành khối lượng ruột bí cùng giá.", reference="Bí đỏ tròn")
    ing("thịt heo xay", "Thịt và sản phẩm thịt", refs["Thịt heo xay"]["sku"], "1", "kg", reference="Thịt heo xay")
    ing("ngò rí", "Rau củ quả và nấm", refs["Ngò rí"]["sku"], ".05", "kg", reference="Ngò rí")
    ing("nước lọc", "Nước dùng", "250517760", "18", "l", {"ml":"1","l":"1000","muỗng canh":"15"}, "Nước nấu tính theo nước uống đóng chai Satori12x1,5L, không phải giá nước máy; rửa/sơ chế ngoài danh sách không tính như nước uống.")

    recipes = []

    def recipe(code, name, source, servings, kind, diet, tools, lines, steps, note):
        result = []
        for ingredient, amount, unit in lines:
            q = (D(amount) / D(servings)).quantize(D(".001"), rounding=ROUND_HALF_UP)
            assert q > 0
            result.append(dict(ingredient=ingredient, source_total=amount, unit=unit, quantity=str(q), rounded=q * D(servings) != D(amount)))
        recipes.append(dict(code=code, name=name, source_url=source, source_servings=servings,
                            loaiMon=kind, loaiChayMan=diet, tools=tools, meals=["TRUA","TOI"],
                            ingredients=result, instructions=steps, editorial_note=note))

    recipe("SV-B01", "Bắp cải luộc chấm nước tương", "https://cookbeo.com/recipes/bap-cai-luoc", 3, "LUOC_HAP", "CHAY", ["Nồi","Bếp"],
           [("bắp cải","400","g"),("gừng","6","g"),("muối",".5","muỗng cà phê"),("bột ngọt",".25","muỗng cà phê"),("nước tương","1","muỗng canh"),("nước lọc","1","l")],
           "1. Bỏ bẹ già, cắt bắp cải thành miếng vừa ăn, rửa sạch. Gừng rửa rồi đập dập.\n2. Đun nước với gừng; nước sôi mới thả rau và một ít muối, bột ngọt. Mở nắp, luộc tới độ mềm mong muốn.\n3. Vớt rau, chấm nước tương. Lượng nước luộc có thể tăng cho ngập rau.",
           "Chọn nhánh nước tương nguyên chất của nguồn, không nhánh trứng/nước mắm. Gừng, nước, gia vị là mức tham khảo; không gán lượng này cho tác giả.")
    recipe("SV-B02", "Lạc rang muối", "https://cookbeo.com/recipes/lac-rang-muoi", 5, "KHAC", "CHAY", ["Chảo","Bếp"],
           [("đậu phộng","200","g"),("dầu ăn","2","muỗng canh"),("muối","2","muỗng cà phê")],
           "1. Nhặt bỏ hạt hỏng; nếu rửa lạc thì để khô ráo.\n2. Cho lạc và dầu vào chảo từ khi nguội, rang lửa nhỏ, đảo đều đến khi chín thơm, tránh cháy. Nguồn hướng dẫn khoảng 35–40 phút cho mẻ 200g.\n3. Rang muối riêng cho khô, tắt bếp rồi xóc cùng lạc, để nguội trước khi dùng.",
           "Không quảng cáo là món nấu5phút. Lượng theo nguồn200g/5người; muỗng muối quy đổi gần đúng. KHAC do taxonomy không có RANG; không gọi món chiên ngập dầu.")
    recipe("SV-B03", "Đậu rán chấm nước tương tỏi ớt", "https://cookbeo.com/recipes/cach-ran-dau-phu", 2, "CHIEN_RAN", "CHAY", ["Chảo","Bếp"],
           [("đậu hũ","2","miếng"),("dầu ăn","4","muỗng canh"),("muối","1","g"),("nước tương","2","muỗng canh"),("tỏi","2","tép"),("ớt hiểm","1","quả"),("chanh",".5","quả")],
           "1. Đậu rửa nhẹ, để thật ráo, cắt miếng. Một bìa đậu ở đây tính tham khảo khoảng100g; không phải kích cỡ cố định ngoài chợ.\n2. Làm nóng dầu trong chảo nhỏ, rán đậu, lật các mặt cho vàng rồi để ráo dầu. Dầu ghi trong dự toán là lượng tham khảo cho mẻ rán, không phải số đo hấp thu.\n3. Băm tỏi, ớt; hòa nước tương với nước cốt chanh rồi cho tỏi, ớt vào. Muối chỉ dùng một ít để sơ chế/chống dính theo điều kiện chảo.",
           "Nguồn2bìa/2người, project chọn1miếng100g; dầu/nước tương/muối là lượng tham khảo. Tính đủ phần chấm, không tính cá kho/rau gợi ý ở ảnh.")
    recipe("SV-B04", "Bắp cải xào tỏi", "https://cookbeo.com/recipes/bap-cai-xao-toi", 3, "XAO", "MAN", ["Chảo","Bếp"],
           [("bắp cải","500","g"),("tỏi","10","tép"),("hành lá","9","g"),("dầu ăn","2","muỗng canh"),("hạt nêm thịt heo","1","muỗng cà phê"),("dầu hào","1","muỗng canh"),("tiêu",".3","g")],
           "1. Bỏ phần già, thái bắp cải, rửa sạch và để ráo. Tỏi bóc vỏ, băm thô; hành lá cắt nhỏ.\n2. Đun nóng dầu, phi tỏi vừa thơm rồi cho rau vào đảo nhanh. Nêm hạt nêm và dầu hào, tiếp tục xào tới khi rau chín.\n3. Thêm hành lá, chút tiêu rồi tắt bếp; dùng nóng. Không cho rau chưa ráo vào dầu nóng.",
           "Giữ nhánh gia vị có thịt heo/dầu hào thường nên MAN, không gắn CHAY từ tên rau. Chọn lượng hạt nêm/dầu/hành/tiêu tham khảo, không giữ chữ thìa mơ hồ như số đo chắc chắn.")
    recipe("SV-B05", "Thịt vai kho tiêu", "https://cookbeo.com/recipes/thit-kho-tieu", 3, "KHO", "MAN", ["Nồi","Bếp"],
           [("thịt vai heo","400","g"),("hành tím","2","củ"),("tỏi","4","tép"),("hành lá","9","g"),("nước mắm","2","muỗng cà phê"),("bột ngọt",".5","muỗng cà phê"),("tiêu","1.333333333333333333333333333","muỗng cà phê"),("dầu ăn","4","muỗng cà phê"),("đường","1","muỗng canh"),("muối","1","g"),("nước lọc","15","ml")],
           "1. Rửa thịt vai, thái miếng vừa ăn; băm hành, tỏi. Ướp thịt với nước mắm, bột ngọt, một phần tiêu, hành tỏi và chút dầu khoảng15–20phút.\n2. Đun đường với phần dầu còn lại ở lửa nhỏ đến nâu nhạt; tắt bếp, thêm nước nóng cẩn thận rồi đảo thịt cùng hành tỏi còn lại.\n3. Kho lửa vừa nhỏ đến thịt chín mềm; thêm tiêu còn lại và hành lá. Lượng gia vị có thể chỉnh theo khẩu vị.",
           "Chọn nạc vai trong hai phần thịt nguồn cho phép. Dầu tổng5mlướp+15mlnướcmàu; tiêu1/3+1muỗng càphê, chia3 rồi làm tròn. Không cộng nước màu thành sản phẩm mua riêng.")
    recipe("SV-B06", "Canh bí đỏ thịt bằm", "https://cooponline.vn/cong-thuc-nau-an/canh-bi-do-thit-bam-mon-canh-ngot-bui-bo-duong-va-de-nau/", 4, "CANH", "MAN", ["Nồi","Bếp"],
           [("bí đỏ","500","g"),("thịt heo xay","200","g"),("hành tím","1","củ"),("tỏi","1","tép"),("nước mắm","1","muỗng canh"),("tiêu",".75","muỗng cà phê"),("hạt nêm thịt heo",".5","muỗng canh"),("hành lá","6","g"),("ngò rí","3","g"),("dầu ăn","1","muỗng canh"),("nước lọc","700","ml")],
           "1. Bí đỏ gọt vỏ, bỏ hạt, cắt miếng; hành tím, tỏi băm; hành lá và ngò rửa sạch. Lượng bí trong dự toán tính trước gọt.\n2. Phi hành tỏi với dầu, xào thịt bằm cho tơi, nêm một phần hạt nêm và nước mắm.\n3. Thêm nước, đun sôi rồi cho bí vào, nấu lửa vừa đến bí mềm và thịt chín. Dùng phần gia vị còn lại để nêm, rắc hành, ngò và tiêu rồi tắt bếp.",
           "Nguồn Co.op4người; dầu và ngò có trong steps dù danh sách thiếu. Giữ tổng hạt nêm1/2muỗngcanh, phần ướp là phần của tổng, không cộng hai lần; hành/ngò là mức tham khảo.")
    return {"status":"COMPOSED_REQUIRES_SQL_REHEARSAL", "policy":"BR-SUP-STUDENT-CATALOG-01 + BR-SUP-RECIPE-ESTIMATE-01", "ingredients":ingredients,"recipes":recipes,
            "notes":["Nguồn/giá/quy đổi lưu ngoàiDB; không thêm schema", "Mọi lượng theo một người, service nhân số người trước làm tròn tiền", "Giá theo website mặc định, không báo là báo giá miềnTrung", "Nước nấu có giá tham khảo đóngchai, không tính nước rửa. Dự toán không là hóa đơn mua nguyên gói", "Chưa chứng nhận nấu thử; không tuyên bố hoàn thành71"]}


def main():
    out = ROOT / "docs/05-data/student-recipes-batch-01.json"
    if out.exists():
        raise RuntimeError("Preserve prepared input")
    data = build()
    names = {i["name"] for i in data["ingredients"]}
    for r in data["recipes"]:
        assert len({x["ingredient"] for x in r["ingredients"]}) == len(r["ingredients"])
        assert all(x["ingredient"] in names for x in r["ingredients"])
    out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print("Composed",len(data["recipes"]),"recipes; SQL tests/seed NOT RUN")


if __name__ == "__main__":
    main()
