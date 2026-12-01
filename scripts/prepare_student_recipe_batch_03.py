"""Compose six source-reviewed student recipes; no SQL, no old payload edits."""

import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = Decimal


def build():
    ingredients = {}
    for number in ["01", "02"]:
        data=json.loads((ROOT/f"docs/05-data/student-recipes-batch-{number}.json").read_text(encoding="utf8"))
        ingredients.update({i["name"]:i for i in data["ingredients"]})

    def add(name, group, product, price, pack, unit, url, factors=None, note="", stock=None):
        fs={"g":"1","kg":"1000"}|(factors or {})
        ingredients[name]=dict(name=name,group=group,standard_unit="g",price_unit=unit,
            price=str((D(price)/D(pack)).quantize(D(".01"),rounding=ROUND_HALF_UP)),factors=fs,
            source=dict(product=product,price=price,pack_quantity=pack,pack_unit=unit,url=url,stock=stock),
            estimate_note=note,source_pack_in_standard_units=str(D(pack)*D(fs[unit])))

    add("su su","Rau củ quả và nấm","Su su kg Co.op", "29000","1","kg","https://cooponline.vn/su-su-kg--s250105954",{"quả":"250"},"Giá trang sản phẩm29.000/kg khác listing cũ14.900, dùng trang sản phẩm mới. Một quả tham khảo250g gồm phần bỏ đi, không giả định mọi quả giống nhau.")
    add("cà rốt","Rau củ quả và nấm","Cà rốt Co.op Select kg","44400","1","kg","https://cooponline.vn/ca-rot-coop-select-kg--s250100872",{"củ":"150"},"Củ cà rốt tham khảo150g trước gọt, không áp hệ số củ hành.")
    add("cải thảo","Rau củ quả và nấm","Cải thảo Co.op Select kg","23900","1","kg","https://cooponline.vn/cai-thao-coop-select-kg--s250102425")
    add("khổ qua","Rau củ quả và nấm","Khổ qua Co.op Select kg","35900","1","kg","https://cooponline.vn/kho-qua-coop-select-kg--s250100675",{"quả":"150"},"Giá binding đợt06/11; mở lại trang timeout, không nói đã live-verify hôm07/11. Nguồn món ghi2quả khoảng300g, hệ số này theo chính nguồn.")
    add("cà tím","Rau củ quả và nấm","Cà tím VietGAP Satrafoods","27900","1","kg","https://www.satrafoods.com.vn/vn/san-pham",{"quả":"300"},"Nguồn công thức1quả khoảng300g; chỉ giá mua nguyên quả, không coi đơn vị quả của mọi rau bằng nhau.")
    add("hạt nêm chay","Gia vị","Hạt nêm chay Knorr nấm hương170g","20300",".170","kg","https://cooponline.vn/hat-nem-chay-knorr-nam-huong-170g--s250110147",{"muỗng cà phê":"5","muỗng canh":"15"},"Sản phẩm ghi rõ chay. Hướng dẫn bán lẻ5g/thìa nhỏ là căn cứ muỗng cà phê tham khảo; muỗng canh lấy3lần. Không áp5g cho hạt nêm thịt heo cũ.")
    add("nước mắm chay","Gia vị","Nước mắm chay Cholimex245ml","22800",".245","l","https://cooponline.vn/nuoc-mam-chay-cholimex-chai-thuy-tinh-245ml--s250102465",{"ml":"1.15","l":"1150","muỗng canh":"17.25"},"Mắm chay, không mắm cá. Mật độ1,15g/ml là ước lượng riêng dự án, không số đo trên nhãn; muỗng canh15ml.")
    add("tương ớt","Gia vị","Tương ớt Cholimex270g","13500",".270","kg","https://cooponline.vn/tuong-ot-cholimex-chai-270g--s250102378",{"muỗng canh":"18"},"Muỗng canh tham khảo18g cho tương ớt này. Thành phần trang bán không nêu thịt/cá, không dùng xốt sa tế tôm.")
    add("ớt sừng","Rau củ quả và nấm","Ớt sừng Phùng Thủy100g","11000",".100","kg","https://www.lottemart.vn/vi-ngc/product/empty-value-0400292100004-p63027",{"quả":"15"},"Một quả ớt sừng tham khảo15g, khác ớt hiểm5g.")
    add("đậu hũ chiên","Đậu và hạt","Đậu hủ chiên Co.op Select Ichi500g","26700",".500","kg","https://cooponline.vn/dau-hu-chien-coop-select-ichi-500g--s250515390",{"miếng":"100"},"Đậu chiên sẵn, không dùng giá đậu trắng/đậu non. Miếng tham khảo100g; chiên lại sơ theo nguồn có dầu riêng, không nhân hiệu suất đậu sống.")
    add("húng quế","Rau củ quả và nấm","Húng quế Organic50g – F","8000",".050","kg","https://cooponline.vn/hung-que-organic-50g-f--s250515826",note="Giá binding đợt06/11, stock0 ở lần thu thập; không cam kết có hàng.5nhánh trong công thức chọn lượng tham khảo5g.",stock=0)
    ingredients["bột ngọt"]["factors"]["muỗng canh"]="12"
    ingredients["bột ngọt"]["estimate_note"] += " Muỗng canh tham khảo12g=3lần muỗng cà phê của chính bột ngọt."
    ingredients["muối"]["factors"]["muỗng canh"]="18"
    ingredients["tỏi"]["factors"]["muỗng cà phê"]="3"
    ingredients["tỏi"]["estimate_note"] += " Tỏi băm muỗng cà phê tham khảo3g lượng mua, không nói là một tép."
    ingredients["hành tím"]["factors"]["muỗng cà phê"]="5"
    ingredients["hành tím"]["estimate_note"] += " Hành băm muỗng cà phê tham khảo5g lượng mua."
    ingredients["ớt hiểm"]["factors"]["muỗng cà phê"]="3"
    ingredients["ớt hiểm"]["estimate_note"] += " Ớt băm muỗng cà phê tham khảo3g."
    recipes=[]

    def r(code,name,url,servings,kind,diet,tools,lines,steps,note):
        result=[]
        for name_i,amount,unit in lines:
            q=(D(amount)/D(servings)).quantize(D(".001"),rounding=ROUND_HALF_UP)
            assert q>0 and unit in ingredients[name_i]["factors"],(name_i,unit)
            result.append(dict(ingredient=name_i,source_total=amount,unit=unit,quantity=str(q),rounded=q*D(servings)!=D(amount)))
        recipes.append(dict(code=code,name=name,source_url=url,source_servings=servings,loaiMon=kind,loaiChayMan=diet,tools=tools,meals=["TRUA","TOI"],ingredients=result,instructions=steps,editorial_note=note))

    r("SV-B16","Su su luộc chấm nước tương tỏi ớt","https://cookbeo.com/recipes/cach-lam-su-su-luoc",3,"LUOC_HAP","CHAY",["Nồi","Bếp"],
      [("su su","3","quả"),("cà rốt","1","củ"),("muối","1","g"),("nước lọc","1.2","l"),("nước tương","2","muỗng canh"),("bột ngọt",".5","muỗng cà phê"),("ớt hiểm","1","muỗng cà phê"),("tỏi","1","muỗng cà phê")],
      "1. Gọt su su, bỏ hạt, rửa rồi cắt khúc; cà rốt gọt, rửa và cắt vừa ăn.\n2. Đun nước sôi, cho cà rốt trước khoảng1phút rồi thêm su su, chút muối. Luộc mở nắp tới chín, vớt để ráo.\n3. Khuấy nước tương với bột ngọt, thêm ớt và tỏi băm để chấm.",
      "Giữ3quả/1củ cho3người; khối lượng quả/củ là ước lượng riêng. Chọn nhánh nước tương, không cộng muối vừng/kho quẹt. Muối1g tham khảo, nước1.2L và số muỗng sốt từ nguồn.")
    r("SV-B17","Cải thảo xào tỏi","https://cookbeo.com/recipes/cai-thao-xao-toi",3,"XAO","CHAY",["Chảo","Bếp"],
      [("cải thảo","500","g"),("tỏi","10","tép"),("hành lá","9","g"),("dầu ăn","1","muỗng canh"),("hạt nêm chay","1","muỗng cà phê"),("nước tương","1","muỗng canh"),("tiêu",".3","g"),("muối","1","g")],
      "1. Tách rửa cải thảo; cắt riêng phần cồi và lá, để ráo. Băm tỏi, cắt hành lá.\n2. Phi tỏi bằng dầu, xào cồi trước khoảng1phút rồi thêm lá.\n3. Nêm hạt nêm chay và nước tương, đảo tới rau chín; thêm hành lá, tiêu rồi tắt bếp.",
      "Chọn dầu thay mỡ, nước tương thay dầu hào và hạt nêm chay trong gia vị chung nguồn. Không thêm thịt/trứng tùy chọn. Gia vị, hành và muối sơ chế là mức tham khảo; dầu1tbsp/rau500g/tỏi10tép theo nguồn. Không tự tạo thời gian tổng còn trống.")
    r("SV-B18","Khổ qua xào trứng","https://cookbeo.com/recipes/kho-qua-xao-trung",4,"XAO","MAN",["Chảo","Bếp"],
      [("khổ qua","2","quả"),("trứng gà","4","quả"),("hành tím","2","củ"),("tỏi","1","tép"),("hành lá","8","g"),("dầu ăn","2.166666666666666667","muỗng canh"),("nước mắm","1","muỗng cà phê"),("dầu hào","1","muỗng cà phê"),("bột ngọt",".25","muỗng cà phê"),("hạt nêm thịt heo",".5","muỗng cà phê"),("tiêu",".3","g"),("muối","2","g")],
      "1. Rửa khổ qua, bỏ ruột hạt, thái mỏng; ngâm nước mát với chút muối rồi xả, để ráo. Băm hành tỏi, cắt hành lá.\n2. Đánh trứng cùng nước mắm và chút dầu. Phi hành tỏi với dầu còn lại, xào khổ qua, nêm dầu hào, bột ngọt, hạt nêm.\n3. Khi khổ qua chín, cho trứng vào đảo nhanh đến chín hẳn; thêm hành lá và tiêu.",
      "Nguồn2quả≈300g/4người, chọn4trong4–5trứng. Tỏi có ở bước phi dù không trong list: chọn1tép tham khảo. Dầu2tbspxào+.5tsptrứng, không bỏ phần trứng. Rượu nếu có là optional không chọn. Gia vị chưa lượng dùng mức tham khảo;MAN do trứng/mắm/hạt nêm.")
    r("SV-B19","Nấm rơm kho tiêu","https://www.dienmayxanh.com/vao-bep/cach-lam-nam-rom-kho-tieu-don-gian-lai-vo-cung-dam-da-bat-com-08440",4,"KHO","CHAY",["Chảo","Bếp"],
      [("nấm rơm","300","g"),("ớt sừng","1","quả"),("hành lá","8","g"),("tỏi","1","muỗng cà phê"),("hành tím","1","muỗng cà phê"),("nước tương","4","muỗng canh"),("nước mắm chay","1","muỗng canh"),("tương ớt","1","muỗng canh"),("hạt nêm chay","1","muỗng cà phê"),("dầu ăn","3","muỗng canh"),("muối","1","muỗng canh"),("đường","1","muỗng canh"),("bột ngọt",".25","muỗng cà phê"),("tiêu",".5","muỗng cà phê"),("nước lọc","4","muỗng canh")],
      "1. Cắt chân nấm, rửa sạch theo nguồn; thái hành lá và ớt. Ướp nấm với đường, hạt nêm chay và một phần dầu khoảng5phút.\n2. Phi tỏi, hành tím bằng dầu còn lại, đảo nấm khoảng2phút. Thêm nước tương, mắm chay, bột ngọt, nước, tiêu và một phần ớt; kho nhỏ lửa, vớt bọt.\n3. Cho tương ớt, kho thêm khoảng10phút tới ngấm và sốt sánh; thêm hành lá, phần ớt còn lại.",
      "Nguồn300g/4người. Chọn dầu1tbspướp+2tbspxào=3, không cộng thêm thành4. Muối1tbsp dùng rửa vẫn tính chi phí, không cho cả vào sốt.4muỗng nước chọn muỗng canh. Hành lá lượng tham khảo. Không chọn mẹo đổi mắm cá hoặc thêm muối cuối.")
    r("SV-B20","Đậu hũ kho tiêu","https://www.dienmayxanh.com/vao-bep/2-cach-lam-dau-hu-kho-nuoc-cot-dua-va-kho-dam-da-nhanh-chong-04706",4,"KHO","CHAY",["Nồi","Chảo","Bếp"],
      [("đậu hũ chiên","5","miếng"),("hành lá","10","g"),("tỏi","4","tép"),("hành tím","1","củ"),("ớt hiểm","2","quả"),("tiêu","10","g"),("nước tương","3","muỗng canh"),("bột ngọt","1","muỗng cà phê"),("muối",".5","muỗng cà phê"),("đường","4","muỗng canh"),("hạt nêm chay","1","muỗng cà phê"),("dầu ăn","4","muỗng canh"),("nước lọc","2","muỗng canh")],
      "1. Chiên sơ lại đậu cho vàng, để ráo rồi cắt miếng. Băm hành tỏi, cắt hành lá và ớt.\n2. Ướp đậu với một phần hành tỏi, muối, bột ngọt, hạt nêm chay, một phần đường, nửa lượng tiêu và nước tương khoảng20phút.\n3. Đun phần đường còn lại cùng nước tới màu cánh gián, cho hành tỏi, đậu vào kho lửa vừa khoảng15phút; thêm hành lá, ớt và tiêu còn lại, nấu chín.",
      "Chỉ công thức thứ2/4người. Đậu chiên miếng tham khảo100g, dùng giá đúng đậu chiên. Dầu chiên lại4tbsp tham khảo, không số đo hấp thu. Đường1ướp+3nước màu=4tbsp;tiêu5+5=10g. Không trộn nguyên liệu/cách nấu của công thức nước cốt dừa.")
    r("SV-B21","Cà tím kho nước tương","https://www.dienmayxanh.com/vao-bep/2-cach-lam-ca-tim-kho-xi-dau-va-kho-dau-hu-ngon-mieng-dam-da-09658",4,"KHO","CHAY",["Chảo","Bếp"],
      [("cà tím","1","quả"),("hành lá","6","g"),("húng quế","5","g"),("ớt hiểm","1","quả"),("nước tương","2","muỗng canh"),("dầu ăn","3","muỗng canh"),("muối","2","g"),("hạt nêm chay","1","muỗng canh"),("đường",".5","muỗng canh"),("bột ngọt",".25","muỗng canh"),("tiêu",".3","g"),("nước lọc","4","muỗng canh")],
      "1. Cà rửa sạch, bỏ cuống, cắt khoanh; ngâm nước muối loãng rồi xả, để ráo. Rửa, cắt hành, húng quế và ớt.\n2. Chiên cà vàng nhẹ hai mặt bằng phần dầu dùng chiên, vớt để ráo.\n3. Phi hành bằng dầu còn lại, cho cà cùng nước tương, nước, hạt nêm chay, đường, bột ngọt; kho nhỏ lửa khoảng7–9phút tới chín và sốt sánh. Thêm húng quế, ớt, tiêu.",
      "Chỉ công thức thứ1:1quả≈300g/4người; dầu2chiên+1kho=3tbsp. Hạt nêm chọn sản phẩm chay. Hành2nhánh→6g/húng5nhánh→5g, muối/tiêu tham khảo riêng; không thiếu húng quế và không thay ngò. Không gộp công thức kho đậu hũ thứ2.")
    used={x["ingredient"] for rcp in recipes for x in rcp["ingredients"]}
    for recipe in recipes:
        assert len({x["ingredient"] for x in recipe["ingredients"]})==len(recipe["ingredients"])
    return dict(status="COMPOSED_REQUIRES_SQL_REHEARSAL",policy="BR-SUP-STUDENT-CATALOG-01 + BR-SUP-RECIPE-ESTIMATE-01",ingredients=[ingredients[n] for n in sorted(used)],recipes=recipes,notes=["Không thêm schema/Business Rule/runtime", "Chay theo đúng sản phẩm gia vị chọn, không đổi lịch sử", "Giá tham khảo web, không bảo đảm giá giao hàng miềnTrung hay còn hàng", "Quy đổi và gia vị tham khảo được ghi riêng; không giả làm số đo nguồn", "Không tính phần nguyên liệu dùng nấu là hóa đơn mua trọn gói", "Không chứng nhận71món hoặc29món cũ, chưa nấu thử thực tế"])


if __name__=="__main__":
    out=ROOT/"docs/05-data/student-recipes-batch-03.json"
    assert not out.exists(), "Preserve prepared payload"
    data=build()
    out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(f"Composed {len(data['recipes'])} recipes; no SQL")
