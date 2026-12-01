"""Manually reconciled second batch; approximate quantities are explicit, no SQL."""

import json
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = Decimal


def build():
    base = json.loads((ROOT / "docs/05-data/student-recipes-batch-01.json").read_text(encoding="utf8"))
    ingredients = {i["name"]: i for i in base["ingredients"]}
    ingredients["dầu hào"]["factors"]["muỗng cà phê"] = "6"
    ingredients["dầu hào"]["estimate_note"] += " Muỗng cà phê tham khảo6g, bằng1/3muỗng canh của chính dầu hào này."

    def add(name, group, product, price, pack, unit, url, factors=None, note=""):
        fs = {"g":"1", "kg":"1000"} | (factors or {})
        ingredients[name] = dict(name=name, group=group, standard_unit="g", price_unit=unit,
            price=str((D(price)/D(pack)).quantize(D(".01"), rounding=ROUND_HALF_UP)), factors=fs,
            source=dict(product=product, price=price, pack_quantity=pack, pack_unit=unit, url=url, stock=None),
            estimate_note=note, source_pack_in_standard_units=str(D(pack)*D(fs[unit])))

    refs = json.loads((ROOT / "docs/05-data/recipe-reviewed-price-bindings-20261106.json").read_text(encoding="utf8"))["mappings"]
    for name, ref, group in [("cải ngọt","Cải ngọt","Rau củ quả và nấm"), ("nấm rơm","Nấm rơm","Rau củ quả và nấm"), ("nấm đùi gà","Nấm đùi gà","Rau củ quả và nấm"), ("mướp hương","Mướp hương","Rau củ quả và nấm")]:
        p = next(r for r in refs if r["ingredient_reference"] == ref)
        add(name, group, p["source_product"], p["source_price_vnd"], str(D(p["pack_quantity_g"])/1000), "kg", p["source_product_url"], note="Giá đúng mặt hàng; lượng rau/nấm tính theo lượng mua trước nhặt/gọt, không giả định hiệu suất100% phần ăn được.")
    add("cà chua", "Rau củ quả và nấm", "BS Cà Chua ĐL 500g", "18950", ".5", "kg", "https://www.lottemart.vn/vi-gvp/product/bs-ca-chua-dl-2040040000002-p1558", {"quả":"100"}, "Một quả cà chua thường tham khảo100g, không áp cho cà bi. Giá khuyến mại web, không phải giá bình quân miền Trung.")
    add("khoai tây", "Rau củ quả và nấm", "Khoai tây túi1kg FoodCoop", "25893", "1", "kg", "https://foodcoop.vn/san-pham/khoai-tay/", note="Giá đã gồmVAT5%; lượng mua trước gọt, không dùng giá khoai chế biến.")
    add("rau lang", "Rau củ quả và nấm", "Rau lang hữu cơ Đại Ngàn túi300g", "18000", ".3", "kg", "https://rauhuucodaingan.com/rau-lang-huu-co-dai-ngan-tui-300gr", {"bó":"300"}, "Một bó/mớ tham khảo300g theo gói bán, không khẳng định mọi bó ở chợ bằng nhau. Nguồn luộc2mớ, xào1bó; giữ hai lượng khác nhau.")
    add("cải ngồng", "Rau củ quả và nấm", "Cải Ngồng Thủy Canh VITEC FARM300g", "32900", ".3", "kg", "https://www.lottemart.vn/vi-tbh/product/cai-ngong-thuy-canh-300g-8938544896648-p75037", note="Không ghép cải ngọt/cải thìa; đây là giá rau đóng gói thủy canh, không khẳng định rẻ nhất.")
    add("rau ngót", "Rau củ quả và nấm", "Rau Ngót300G Lotte", "19900", ".3", "kg", "https://www.lottemart.vn/vi-dni/product/rau-ngot-300g-0412134210000-p228561")
    add("bột canh", "Gia vị", "Bột canh Hải Châu190g", "5300", ".190", "kg", "https://winmart.vn/products/hai-chau-bot-canh-hai-chau-goi-190g--s10008620", {"muỗng cà phê":"5"}, "Muỗng cà phê tham khảo5g riêng hỗn hợp này. Thành phần AEON/manufacturer: muối/MSG/đường/tỏi/tiêu/INS631/627; chưa chứng minh nguồn gốc chất điều vị để chứng nhận thuần chay.")
    # Only meat dishes use this seasoning until plant origin is verified.
    # Rau lang xào uses the source's salt alternative? It does not: keep it staged,
    # not silently replace bot canh and claim fidelity/vegetarian certification.
    price_ledger = json.loads((ROOT / "docs/05-data/student-batch-prices-20261106.json").read_text(encoding="utf8"))
    egg = next(p for p in price_ledger["products"] if str(p.get("sku")) == "250103390")
    egg_url = None
    for receipt in price_ledger["receipts"]:
        html = (ROOT / ".tmp/student-batch-prices-20261106" / (receipt["sha256"]+".html")).read_text(encoding="utf8")
        page = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)[1])
        for product in page["props"]["pageProps"]["serverProducts"]:
            if str(product["sku"]) == "250103390":
                egg_url = "https://cooponline.vn"+product["link"]["as"]["pathname"]
    assert egg_url
    add("trứng gà", "Trứng và sữa", egg["name"], str(egg["price_vnd"]), "10", "quả", egg_url, {"quả":"60"}, "Giá một quả=giá hộp10quả/10;60g/quả gồm vỏ theo quy cách, không coi đó là60g trứng ăn được.")
    recipes = []

    def r(code, name, slug, people, kind, diet, lines, steps, note, tools=None, url=None):
        entries=[]
        for n, a, u in lines:
            q=(D(a)/D(people)).quantize(D(".001"), rounding=ROUND_HALF_UP)
            assert q>0 and n in ingredients and u in ingredients[n]["factors"], (n,u)
            entries.append(dict(ingredient=n, source_total=a, unit=u, quantity=str(q), rounded=q*D(people)!=D(a)))
        recipes.append(dict(code=code, name=name, source_url=url or "https://cookbeo.com/recipes/"+slug, source_servings=people,
            loaiMon=kind, loaiChayMan=diet, tools=tools or ["Nồi","Bếp"], meals=["TRUA","TOI"], ingredients=entries,
            instructions=steps, editorial_note=note))

    r("SV-B07", "Canh cà chua trứng", "cach-nau-canh-ca-chua-trung", 3,"CANH","MAN",
      [("trứng gà","3","quả"),("cà chua","5","quả"),("hành tím","3","củ"),("hành lá","9","g"),("ngò rí","3","g"),("nước mắm","4","muỗng cà phê"),("bột canh","4.5","muỗng cà phê"),("bột ngọt",".5","muỗng cà phê"),("dầu ăn","2","muỗng canh"),("nước lọc","1.2","l")],
      "1. Rửa cà chua, băm một phần, phần còn lại bổ múi; băm hành tím, cắt hành ngò. Đánh trứng với phần nước mắm dùng ướp.\n2. Phi hành với dầu, xào cà băm cùng chút bột canh. Thêm nước, đun sôi, cho phần cà còn lại.\n3. Rót trứng từ từ, khuấy nhẹ, nấu chín hẳn. Nêm phần gia vị còn lại, thêm hành ngò.",
      "Nguồn3người. Tổng mắm1ướp+3nêm=4tsp; bột canh.5xào+4nêm=4.5tsp, không cộng lặp. Nước chọn1.2L trong khoảng1.2–1.5L. Hành/ngò lượng tham khảo. Không thêm đậu/thì là tùy chọn.")
    r("SV-B08", "Đậu phụ sốt cà chua", "dau-sot-ca-chua",3,"KHAC","MAN",
      [("đậu hũ","4","miếng"),("cà chua","3","quả"),("hành tím","2","củ"),("hành lá","9","g"),("dầu ăn","6","muỗng canh"),("nước mắm","1","muỗng cà phê"),("dầu hào","1","muỗng cà phê"),("hạt nêm thịt heo","1","muỗng cà phê"),("bột ngọt",".25","muỗng cà phê"),("tiêu",".3","g"),("nước lọc","60","ml")],
      "1. Đậu để ráo, cắt miếng rồi rán vàng nhẹ trong chảo nhỏ. Băm hành tím, thái cà chua và hành lá.\n2. Phi hành, xào cà cho mềm; nêm hạt nêm, thêm ít nước tạo sốt.\n3. Cho đậu vào sốt, nêm mắm, dầu hào, bột ngọt; rim cho ngấm và chín, thêm hành lá, tiêu.",
      "Nguồn4bìa/3người. Một miếng tham khảo100g. Dầu6tbsp gồm4rán+2sốt, không số đo hấp thu; nước và gia vị chưa định lượng là mức dự án. MAN vì mắm/dầu hào/hạt nêm thịt. Không chọn ketchup/đường tùy chọn.", ["Chảo","Bếp"])
    r("SV-B09", "Cải ngồng xào tỏi", "cai-ngong-xao-toi",2,"XAO","MAN",
      [("cải ngồng","400","g"),("tỏi","10","tép"),("dầu ăn","2","muỗng canh"),("hạt nêm thịt heo","1","muỗng cà phê"),("dầu hào","1","muỗng canh"),("tiêu",".2","g"),("nước lọc","2","muỗng canh")],
      "1. Nhặt cải, rửa sạch, để ráo; tỏi bóc vỏ, đập dập.\n2. Phi tỏi với dầu, cho cải vào xào lửa lớn, thêm chút nước để rau không khô cháy.\n3. Nêm hạt nêm, dầu hào; đảo tới chín, rắc tiêu và dùng nóng.",
      "Chọn10trong10–12tép nguồn; không cộng7–8tép tỏi phi trang trí tùy chọn. Nước2thìa chọn muỗng canh; dầu/gia vị tham khảo. MAN do sản phẩm gia vị, không suy CHAY từ rau.", ["Chảo","Bếp"])
    r("SV-B10", "Khoai tây xào tỏi", "khoai-tay-xao-toi",3,"XAO","MAN",
      [("khoai tây","600","g"),("tỏi","10","tép"),("hành lá","9","g"),("dầu ăn","2","muỗng canh"),("hạt nêm thịt heo","1","muỗng cà phê"),("dầu hào","1","muỗng canh"),("tiêu",".3","g"),("nước lọc","120","ml")],
      "1. Gọt khoai, rửa sạch, thái lát khoảng0,3–0,5cm; đập tỏi, cắt hành.\n2. Phi tỏi, cho khoai vào đảo rồi thêm nước và gia vị. Đậy nắp nấu lửa vừa nhỏ, đảo nhẹ để khoai không nát.\n3. Khi khoai chín mềm, thêm hành lá và tiêu rồi tắt bếp.",
      "Nguồn600g/3người, tổng chuẩn bị+nấu45phút, không gọi món5phút. Hơn nửa bát nước chọn tham khảo120ml riêng công thức; không thiết lập hệ số mọi bát. Gia vị/dầu/hành lượng dự án.", ["Chảo","Bếp"])
    r("SV-B11", "Rau lang luộc chấm nước tương", "rau-lang-luoc",3,"LUOC_HAP","CHAY",
      [("rau lang","2","bó"),("muối","1","muỗng cà phê"),("bột ngọt",".25","muỗng cà phê"),("nước lọc","1.5","l"),("nước tương","2","muỗng canh"),("tỏi","2","tép"),("ớt hiểm","1","quả")],
      "1. Nhặt rau bỏ lá vàng và cọng già, rửa sạch, để ráo. Băm tỏi, ớt cho phần chấm.\n2. Đun đủ nước, nước sôi mạnh mới cho rau, chút muối và bột ngọt. Mở nắp, luộc vừa chín.\n3. Vớt rau, chắt nước đọng; dùng cùng nước tương tỏi ớt.",
      "Nguồn2mớ/3người, mớ chuẩn hóa gần đúng300g. Chọn nước tương tỏi ớt nguồn cho phép, không mắm tôm/kho quẹt. Nước/gia vị/chấm là lượng tham khảo, không đưa mẹo chanh tùy chọn thành bắt buộc.")
    r("SV-B12", "Canh nấm rơm đậu hũ", "canh-nam-rom",3,"CANH","MAN",
      [("nấm rơm","200","g"),("nấm đùi gà","100","g"),("đậu hũ","200","g"),("hành tím","3","củ"),("hành lá","9","g"),("ngò rí","3","g"),("hạt nêm thịt heo","1","muỗng cà phê"),("bột canh",".5","muỗng cà phê"),("bột ngọt",".25","muỗng cà phê"),("nước mắm","1","muỗng cà phê"),("muối","1","g"),("dầu ăn","1.25","muỗng canh"),("nước lọc","1.2","l")],
      "1. Nhặt rửa nấm, cắt vừa ăn; đậu cắt miếng, băm hành tím, cắt hành ngò. Ướp nấm với hạt nêm.\n2. Phi hành, đảo nấm khoảng1phút, thêm nước và đun sôi.\n3. Cho đậu vào, nêm phần gia vị còn lại, nấu thêm khoảng3phút; thêm hành ngò, tắt bếp.",
      "Chọn nấm đùi gà trong phương án nấm phụ của nguồn. Nước chọn1.2L, dầu hơn1tbsp chọn1.25. Hạt nêm1tsp ướp chỉ tính1lần. Gia vị chưa lượng và rau thơm là tham khảo. MAN do mắm/hạt nêm.")
    r("SV-B13", "Mướp xào nấm", "muop-xao-nam",3,"XAO","MAN",
      [("mướp hương","400","g"),("nấm rơm","300","g"),("nấm đùi gà","200","g"),("hành tím","3","củ"),("hành lá","9","g"),("dầu ăn","2","muỗng canh"),("nước mắm","1","muỗng cà phê"),("hạt nêm thịt heo","1","muỗng cà phê"),("dầu hào","1","muỗng canh"),("tiêu",".3","g"),("muối","1","g")],
      "1. Nhặt rửa nấm, cắt miếng; gọt mướp, thái lát dày vừa. Băm hành tím, cắt hành lá.\n2. Phi hành với dầu, xào nấm trước khoảng3phút.\n3. Thêm mướp, nêm mắm, hạt nêm và dầu hào. Đảo đến nguyên liệu chín, thêm hành lá và tiêu.",
      "Nguồn500g nấm hỗn hợp; dự án chọn300g rơm+200g đùi gà trong các nấm nguồn cho phép, không nói tác giả chốt tỷ lệ. Dầu2tbsp từ bước nấu; gia vị còn lại tham khảo. Muối sơ chế lượng nhỏ được tính.", ["Chảo","Bếp"])
    r("SV-B14", "Canh cải ngọt thịt bằm", "",3,"CANH","MAN",
      [("cải ngọt","400","g"),("thịt heo xay","200","g"),("hành lá","6","g"),("dầu ăn","1","muỗng cà phê"),("nước mắm",".5","muỗng canh"),("muối","1","muỗng cà phê"),("đường",".5","muỗng cà phê"),("bột ngọt",".5","muỗng cà phê"),("tiêu",".3","g"),("nước lọc","1.5","l")],
      "1. Rửa rau, cắt đoạn; rửa hành lá, đập phần đầu trắng.\n2. Đun nước, cho dầu và đầu hành, thêm thịt bằm, khuấy tơi và vớt bọt.\n3. Thịt chín cho cải vào, nêm muối, đường, bột ngọt và nước mắm; nấu rau chín, rắc tiêu.",
      "Nguồn3người, đủ dầu1tsp/mắm.5tbsp/nước1.5L; không tự thêm tỏi/hành tím hoặc đổi sang phi thịt. Hai nhánh hành quy tham khảo6g, tiêu tham khảo.", url="https://www.dienmayxanh.com/vao-bep/cach-nau-canh-cai-ngot-thit-bam-thanh-mat-nhe-vi-cho-bua-com-12460")
    r("SV-B15", "Canh rau ngót thịt bằm", "",3,"CANH","MAN",
      [("rau ngót","200","g"),("thịt heo xay","150","g"),("hành tím","2","củ"),("hạt nêm thịt heo","4","muỗng cà phê"),("bột ngọt","1","muỗng cà phê"),("muối","1","muỗng cà phê"),("tiêu",".3","g"),("nước lọc","1","l")],
      "1. Tuốt rau ngót, rửa sạch; băm hành tím. Ướp thịt với hành và một phần hạt nêm, bột ngọt, muối khoảng15phút.\n2. Đun nước, cho thịt vào, khuấy tơi và vớt bọt, nấu thịt chín.\n3. Cho rau ngót, nêm phần gia vị còn lại và nấu rau chín; rắc chút tiêu.",
      "Chọn nhánh luộc thịt trực tiếp, không nhánh xào tùy chọn nên không thêm dầu. Tổng hạt nêm1tspướp+1tbspnêm=4tsp; MSG.5+.5=1tsp; muối.5+.5=1tsp. Tiêu lượng tham khảo.", url="https://www.dienmayxanh.com/vao-bep/cach-nau-canh-rau-ngot-thit-bam-thanh-mat-don-gian-cho-bua-10653")
    used={x["ingredient"] for recipe in recipes for x in recipe["ingredients"]}
    return dict(status="COMPOSED_REQUIRES_SQL_REHEARSAL", policy=base["policy"], ingredients=[ingredients[n] for n in sorted(used)], recipes=recipes,
        notes=base["notes"]+["Rau lang xào tỏi còn chờ xác minh nguồn gốc chất điều vị trong bột canh trước gắnCHAY; không seed nhầm chỉ từ tên rau.", "Không chứng nhận29món cũ, không thêm threshold nghiệp vụ mới."])


if __name__ == "__main__":
    path=ROOT / "docs/05-data/student-recipes-batch-02.json"
    assert not path.exists(), "Preserve prepared input"
    data=build()
    for recipe in data["recipes"]:
        assert len({x["ingredient"] for x in recipe["ingredients"]})==len(recipe["ingredients"])
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(f"Composed {len(data['recipes'])} recipes; SQL NOT RUN")
