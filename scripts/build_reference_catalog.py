"""Compile editorial adaptations and provenance; no Database writes."""

import hashlib
import html
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/05-data"

METHODS = {
    "canh": (
        "Nồi",
        "Cho phần thịt hoặc hải sản vào nước đang sôi, nấu chín; với sườn và gà, hầm đến mềm rồi mới thêm rau củ. Cho rau lá và rau thơm vào sau cùng, nêm gia vị rồi dùng nóng.",
    ),
    "xao": (
        "Chảo",
        "Làm nóng dầu, phi tỏi. Xào chín phần thịt hoặc hải sản trước rồi để riêng. Xào rau củ từ loại lâu chín đến loại nhanh chín, cho phần đạm trở lại và đảo cùng gia vị. Món không có thịt thì xào nấm, đậu hoặc rau trực tiếp.",
    ),
    "kho": (
        "Nồi",
        "Ướp phần đạm với gia vị. Làm nóng dầu và tỏi, cho nguyên liệu chính vào đảo săn. Thêm rau củ cùng lượng nước vừa xâm xấp; đun nhỏ lửa đến khi chín mềm và nước kho sánh lại.",
    ),
    "nuong": (
        "Lò nướng",
        "Ướp nguyên liệu chính với tỏi, dầu và các gia vị trong danh sách. Làm nóng lò ở 180°C; xếp lên khay, nướng và trở mặt để chín đều. Rau củ cắt nhỏ có thể cho vào khay sau; kiểm tra phần thịt sát xương đã chín trước khi lấy ra.",
    ),
    "salad": (
        "Chảo",
        "Rửa và để ráo rau, cắt trái cây thành miếng vừa ăn. Áp chảo phần thịt hoặc cá đến chín rồi để nguội bớt. Nếu có trứng thì luộc chín và cắt miếng. Trộn với rau, trái cây và phần xốt trong danh sách ngay trước khi ăn.",
    ),
    "apchao": (
        "Chảo",
        "Thấm ráo thịt, ướp với tỏi và gia vị. Áp chảo từng mặt đến khi thịt chín. Làm chín rau củ riêng rồi xếp cùng thịt; pha mù tạt với mayonnaise thành xốt ăn kèm.",
    ),
    "mi": (
        "Nồi",
        "Luộc mì theo hướng dẫn trên bao bì, để ráo. Nấu chín phần đạm và rau nấm; nếu có kem, bơ hoặc cà chua cô đặc thì thêm vào để tạo xốt và trộn cùng mì. Với món có nước dùng, đun sôi nước dùng, nấu chín các thành phần rồi chan lên mì.",
    ),
    "mien": (
        "Chảo",
        "Ngâm hoặc luộc sợi mì, miến, bánh đa hay hủ tiếu theo loại nguyên liệu rồi để ráo. Phi tỏi, xào chín phần đạm và rau củ. Cho sợi vào, thêm gia vị và ít nước nếu cần, đảo nhẹ đến khi chín đều.",
    ),
    "pho": (
        "Nồi",
        "Đun sôi nước dùng với gừng và hành tây; nấu chín các phần thịt. Trụng bánh phở và giá, chia vào tô. Thái thịt, thêm hành lá rồi chan nước dùng sôi. Phần rau thơm được rửa sạch, để riêng.",
    ),
    "chien": (
        "Chảo",
        "Thấm ráo nguyên liệu. Nếu có trứng, bột mì hoặc bột chiên thì áo theo thứ tự bột khô, trứng, bột ngoài; loại bột pha nước làm theo bao bì. Chiên từng mẻ đến chín đều bên trong, vớt ra để ráo. Rau sống và xốt được dùng riêng, không cho tất cả vào chảo.",
    ),
    "nhoi": (
        "Chảo",
        "Dàn mỏng ức gà, đặt thịt nguội và phô mai vào giữa rồi cuộn kín. Áo bột mì, trứng và bột chiên xù. Chiên vừa lửa đến khi phần gà bên trong chín hoàn toàn; để ráo, cắt khoanh và dùng với mayonnaise.",
    ),
    "khoquet": (
        "Nồi",
        "Thắng phần mỡ, cho tỏi và tôm khô hoặc cá vào đảo thơm. Thêm nước mắm, đường và ít nước, đun nhỏ lửa đến khi phần đạm chín và xốt sánh. Luộc riêng rau củ rồi dùng để chấm.",
    ),
    "vien": (
        "Nồi",
        "Bóp nhuyễn đậu hũ, trộn với thịt xay, rau củ băm nhỏ và bột bắp. Nêm gia vị, vo viên, hấp hoặc nấu nhẹ trong ít nước đến chín hoàn toàn. Rắc hành lá trước khi dùng.",
    ),
    "com": (
        "Chảo",
        "Dùng cơm đã nấu chín và bảo quản đúng cách. Phi tỏi, xào chín phần đạm và rau củ; nếu có trứng thì đảo chín trước. Cho cơm vào đảo tơi với gia vị đến khi toàn bộ món nóng đều.",
    ),
    "comnam": (
        "Chảo",
        "Làm chín phần thịt, trứng, bắp và rau củ, cắt nhỏ. Trộn với cơm chín còn ấm, nêm nhẹ rồi dùng dụng cụ sạch nắm thành viên. Thêm rong biển sau cùng và dùng ngay.",
    ),
    "xoivien": (
        "Chảo",
        "Xào chín thịt, giò sống, lạp xưởng và nấm đã ngâm; trứng muối được làm chín trước. Dàn xôi thành lớp, cho nhân vào giữa và vo kín. Chiên vàng mặt ngoài, để ráo dầu rồi dùng nóng.",
    ),
    "hap": (
        "Xửng hấp",
        "Ngâm mềm miến và nấm khô, băm rau củ. Bóp nhuyễn đậu hũ, trộn tất cả với chao và bột năng. Cho vào khuôn chịu nhiệt, hấp đến khi hỗn hợp chín và kết dính rồi để nguội bớt để cắt.",
    ),
    "nuongnoi": (
        "Nồi đất chịu nhiệt",
        "Ướp gà với tỏi, nước tương và gia vị. Lót hành tím, lá chanh trong nồi đất chịu nhiệt, xếp gà lên trên, đậy nắp và nấu lửa nhỏ. Trở gà, thêm chút nước nếu nồi khô, nấu đến khi chín sát xương.",
    ),
    "phoxao": (
        "Chảo",
        "Trộn bánh phở với trứng, áp chảo thành lớp giòn rồi để riêng. Xào chín thịt bò, thêm cải và gia vị, đảo đến khi rau chín. Bày phần xào lên bánh phở ngay trước khi dùng.",
    ),
    "xot": (
        "Nồi",
        "Phi tỏi, hành tím và gừng. Xào chín thịt xay, thêm nước tương, ớt và ít nước để tạo xốt. Cho đậu hũ cắt miếng vào, đun nhẹ cho nóng đều mà không làm vỡ đậu, rắc hành lá.",
    ),
    "comthit": (
        "Chảo",
        "Phi tỏi và hành tím, xào chín thịt xay cùng sa tế và tương ớt. Cho thịt lên cơm nóng, thêm hành lá và dưa leo đã rửa sạch, cắt lát.",
    ),
    "comtrung": (
        "Chảo",
        "Xào cà rốt, bắp và thanh cua với tỏi. Cho cơm vào đảo nóng, nêm nước tương. Làm trứng mềm trong chảo riêng rồi phủ lên cơm; dùng trứng đã chín phù hợp khi không dùng trứng lòng đào.",
    ),
    "comnieu": (
        "Nồi cơm điện",
        "Vo gạo; ngâm mềm sườn chay và nấm, luộc hạt sen. Cho gạo vào nồi với nước dừa và nước theo hướng dẫn loại gạo. Thêm rau củ, nấm và sườn chay, nấu chín rồi xới đều.",
    ),
}


def classify(name):
    n = name.casefold()
    if any(x in n for x in ["chay", "đậu hũ", "đậu phộng", "hạnh nhân", "hạt sen"]):
        return "Đậu và hạt", 60000
    if any(x in n for x in ["nước dùng", "nước lọc"]):
        return "Nước dùng", 10000
    if any(
        x in n
        for x in [
            "nước mắm",
            "nước tương",
            "dầu",
            "muối",
            "tiêu",
            "tỏi",
            "hành tím",
            "gia vị",
            "bột cà ri",
            "bột ngũ",
            "bột hành",
            "ớt bột",
            "sa tế",
            "mù tạt",
            "mayonnaise",
            "mật ong",
            "đường",
            "giấm",
            "mắm",
            "chao",
            "quế",
            "hoa hồi",
            "nước cốt",
            "me vắt",
            "rượu",
            "tương ớt",
            "lá oregano",
        ]
    ):
        return "Gia vị", 80000
    if any(x in n for x in ["cá", "tôm", "cua", "mực", "nghêu", "hàu", "sò", "tép", "lươn"]):
        return "Thủy sản", 160000
    if any(
        x in n
        for x in [
            "thịt",
            "sườn",
            "gà",
            "bò",
            "vịt",
            "heo",
            "giò",
            "chả",
            "lạp xưởng",
            "xúc xích",
            "mỡ",
            "nhộng",
            "xá xíu",
        ]
    ):
        return "Thịt và sản phẩm thịt", 120000
    if any(x in n for x in ["trứng", "phô mai", "bơ lạt", "kem sữa"]):
        return "Trứng và sữa", 100000
    if any(
        x in n for x in ["cơm", "gạo", "mì", "miến", "bánh phở", "bánh đa", "hủ tiếu", "bột", "xôi"]
    ):
        return "Ngũ cốc và bột", 40000
    return "Rau củ quả và nấm", 35000


def main():
    raise RuntimeError(
        "Legacy synthetic recipe builder is disabled after fidelity audit 2026-11-06. "
        "Do not regenerate or publish templated instructions/estimated ingredient amounts. "
        "Use individually verified source recipes and a reviewed replacement plan."
    )
    sources = json.loads((ROOT / ".tmp/catalog-sources/recipes.json").read_text(encoding="utf8"))
    recipes = []
    catalog = {}
    for row in (
        (ROOT / "scripts/catalog_curated_recipes.txt").read_text(encoding="utf8").splitlines()
    ):
        if not row.strip() or row.startswith("#"):
            continue
        index, diet, method, raw = row.split("|")
        source = sources[int(index) - 1]
        ingredients = {name: Decimal(q) for name, q in (part.split(":") for part in raw.split(";"))}
        for name, q in [("Muối", "0.5"), ("Dầu ăn", "5"), ("Tiêu", "0.2"), ("Tỏi", "3")]:
            ingredients.setdefault(name, Decimal(q))
        if method in ("canh", "pho", "mi") and not any("Nước dùng" in n for n in ingredients):
            ingredients["Nước lọc"] = Decimal("350" if method == "canh" else "150")
        for name in ingredients:
            group, price = classify(name)
            if name == "Nước lọc":
                price = 1000
            catalog[name] = {
                "name": name,
                "group": group,
                "price_per_kg": price,
                "price_basis": "SYNTHETIC_DEVELOPMENT_ESTIMATE",
                "unit": "g",
            }
        name = html.unescape(source["recipe"]["name"]).strip()
        if name.isupper():
            name = name[:1].upper() + name[1:].lower()
        tool, instruction = METHODS[method]
        intro = "Công thức tham khảo đã biên soạn lại cho một người; thành phần giản lược và định lượng do dự án xây dựng, không phải bản sao định lượng của nguồn. "
        prep = "Sơ chế sạch nguyên liệu, tách dụng cụ cho thực phẩm sống và chín. Cân theo danh sách cho một người; rau củ cắt miếng vừa ăn. "
        if any("Măng" in n or "măng" in n for n in ingredients):
            prep += "Dùng măng đã luộc kỹ, xả lại và để ráo; không dùng măng sống trực tiếp. "
        recipes.append(
            {
                "source_index": int(index),
                "name": name,
                "diet": diet,
                "method": method,
                "people": 1,
                "ingredients": [{"name": n, "quantity_g": str(q)} for n, q in ingredients.items()],
                "tools": list(
                    dict.fromkeys(
                        [tool, "Bếp"]
                        + (["Nồi"] if method in ["mi", "mien", "salad", "khoquet"] else [])
                    )
                ),
                "meals": ["SANG", "TRUA", "TOI"]
                if method
                in [
                    "pho",
                    "mi",
                    "mien",
                    "com",
                    "comnam",
                    "comthit",
                    "comtrung",
                    "comnieu",
                    "phoxao",
                ]
                else ["TRUA", "TOI"],
                "instructions": intro
                + "\n\n"
                + prep
                + "\n\n"
                + instruction
                + "\n\nNguồn tham khảo: "
                + source["url"],
                "description": "Định lượng biên soạn cho 1 người; giá dự toán giả định để thử nghiệm development, chưa phải giá khảo sát. Nguồn: "
                + source["url"],
                "source": {
                    "url": source["url"],
                    "name": html.unescape(source["recipe"]["name"]),
                    "yield": source["recipe"].get("recipeYield"),
                    "page_sha256": source["page_sha256"],
                },
                "adaptation": "EDITORIAL_SIMPLIFICATION_NOT_VERBATIM; quantities/prices/tool/meal assignments are generated development data",
            }
        )
    assert len(recipes) >= 100 and len({r["name"].casefold() for r in recipes}) == len(recipes)
    assert all(Decimal(i["quantity_g"]) > 0 for r in recipes for i in r["ingredients"])
    OUT.mkdir(exist_ok=True)
    data = {
        "version": "20261102-v1",
        "source": "Món Ngon Mỗi Ngày; exact recipe URLs attached",
        "recipes": recipes,
        "ingredients": list(catalog.values()),
        "schema_change": False,
    }
    path = OUT / "reference-catalog.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    print(
        json.dumps(
            {
                "recipes": len(recipes),
                "ingredients": len(catalog),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
