"""Record the ingredient/method desk review, never invent a seed-ready recipe.

Classifications and tools below are editorial proposals based on the inspected
recipe steps, not inferred by a name classifier, not original SRS requirements.
This records an intake review, not a cooking trial or cost certification.
"""

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEWS = """001|KHAC|Nồi chiên không dầu,Chảo,Bếp|Ướp sườn bằng gói xốt; nướng hai nhiệt độ; thơm có bước áp chảo riêng.
002|KHAC|Chảo,Nồi,Bếp|Gà và thơm áp chảo riêng; có húng lủi và mayonnaise trong cách làm, không chỉ danh sách chính.
003|CANH|Nồi,Bếp|100g tôm làm nhân là phần của tổng 200g; bột ngọt có hai lần nêm phải tổng hợp, không nhân đôi tôm.
004|CANH|Nồi,Bếp|Gia vị lẩu Thái chia ướp và nấu; kèo nèo vào cuối, không thay bằng rau khác.
005|CANH|Nồi,Bếp|Nghêu 400g là nguyên con, tách thịt và giữ nước luộc; không mua 400g thịt nghêu thay thế.
006|KHAC|Chảo,Nồi,Bếp|Bắp được luộc, xiên bò áp chảo; mù tạt có cả phần ướp lẫn xốt chấm.
007|MON_TINH_BOT|Nồi,Chảo,Bếp,Máy xay|Cua được luộc và gỡ thịt, một phần xay xốt; bơ 20g+30g bằng tổng 50g.
008|MON_NUOC|Nồi áp suất,Bếp|Xương bò được hầm hai đợt rồi lọc nước dùng; không cộng thêm nước dùng mua sẵn vào tiền xương.
009|MON_NUOC|Nồi,Chảo,Bếp|Bò xào riêng rồi chan nước phở; táo trong gợi ý tráng miệng không phải nguyên liệu phở.
010|MON_NUOC|Nồi,Bếp|Nạm hầm, bắp hoa trụng; chọn nhánh nồi thường, không bắt buộc đồng thời nồi áp suất.
011|CHIEN_RAN|Chảo,Bếp|Ức gà nhồi thịt nguội/phô mai, áo bột hai lần; dầu hấp thu được ghi riêng ở nguồn.
012|CANH|Nồi,Chảo,Bếp|Cua đồng xay lọc, cá quết với thịt rồi chiên; giữ hai phần này, không thay bằng canh thịt chung.
013|XAO|Chảo,Bếp|Xào tôm nấm trước, cải xoong sau; dầu hào dùng hai lần, nước bột năng phải đối chiếu cách dùng.
014|CANH|Nồi,Bếp|Giò sống và tôm được nhồi lên nấm; có nước dùng gà, không phân loại chay theo tên nấm/rong biển.
015|CANH|Nồi,Bếp|Gà xào rồi nấu với lá giang và gói lẩu Thái; không bỏ gói gia vị khỏi dự toán.
016|CANH|Nồi,Bếp|Má đùi rút xương cuộn giò và cọng rau; cần ghi phần gà trước/sau lọc xương khi tính giá.
017|XAO|Chảo,Bếp|Dừa nạo được vắt thành nước cốt và nước dão; không cộng cả dừa nguyên liệu lẫn hai thành phẩm như mua riêng.
018|XAO|Chảo,Bếp|Cua chần gừng/rượu rồi xào măng và nấm; gừng/rượu xuất hiện trong bước sơ chế.
019|XAO|Nồi,Chảo,Bếp|Rau chần, hải sản xào rồi để riêng; bột năng khô ướp và nước thêm phải tách khỏi khối lượng tôm/mực.
020|KHO|Nồi,Chảo,Bếp|Vịt áp chảo bớt mỡ rồi kho với nước dừa, măng và sấu; giữ đúng măng đã luộc.
021|MON_TINH_BOT|Chảo,Bếp|Nghêu nguyên vỏ 2kg, dùng phần nước hấp để pha xốt; không tính 2kg thịt nghêu.
022|MON_TINH_BOT|Nồi,Chảo,Bếp|Miến có trong bước trụng/áp chảo nhưng danh sách chưa ghi lượng miến; thiếu lượng nguyên liệu chính.
023|KHO|Chảo,Bếp|Mỡ heo tạo tóp và mỡ nước dùng kho; không cộng thêm toàn bộ mỡ nước mua riêng khi đã tính mỡ heo.
024|CHIEN_RAN|Chảo,Nồi,Bếp|Nguồn dùng Tonkatsu đóng gói cùng cơm và súp miso; phải xác định phạm vi món hay cả phần ăn.
025|CANH|Nồi,Bếp|Cà rốt 50g+30g và diễn giải 70g+10g đều tổng 80g; không cộng cả bốn số thành 160g.
026|XAO|Nồi,Chảo,Bếp|Tôm có bước chần rồi lột vỏ; trứng cút là loại đã luộc bóc vỏ, cần giá/quy đổi đúng trạng thái.
027|CANH|Nồi,Bếp|Bí một trái cần ước lượng riêng; hạt nêm ướp và nêm nước canh là hai lần, không bỏ một lần.
028|KHAC|Nồi chiên không dầu|Ướp sườn, nướng hai lượt; rau ăn kèm có lượng ở phần cách dùng, phải xác định phạm vi dự toán.
029|CANH|Nồi,Bếp|Mục Sơ chế đang lặp nội dung cách dùng; không xem đó là hướng dẫn chuẩn bị đã đầy đủ.
030|KHAC|Lò nướng,Nồi,Bếp|Có rau ngâm chua và mỡ hành ở cách dùng; chọn nhánh lò nướng, không bắt thêm nồi chiên như điều kiện đồng thời.
031|CANH|Nồi,Chảo,Bếp|Nghêu xào rồi để riêng, mướp và rau nấu trước; rau dền cơm không tự thay thành rau dền loại khác.
032|KHO|Nồi,Chảo,Bếp|Chả cá chiên sơ rồi kho cà chua và cho trứng; mayonnaise nêm xốt cần có trong thành phần.
033|XAO|Chảo,Bếp|Đọt su là phần ngọn, không phải quả su su; có nước mắm và bột ngọt ở bước xào.
034|CANH|Nồi,Bếp|Sườn nấu trước, bắp/cà rốt/sen/nấm sau, bông cải cuối; nấm hương cần xác định khô/tươi.
035|MON_TINH_BOT|Nồi,Chảo,Bếp|Cơm gạo lứt là cơm chín; nghêu nguyên vỏ, lòng đỏ trứng chia hai lần không cộng đôi.
036|KHAC|Nồi chiên không dầu|Xốt ướp chia 2/3 và 1/3; mayonnaise 2M ướp +3M chấm bằng tổng 5M.
037|CHIEN_RAN|Chảo,Bếp|Tôm nguồn là hấp đông lạnh, còn rau/bắp được chiên bột; cần giá đúng loại tôm, lượng bột và dầu.
038|CHIEN_RAN|Chảo,Bếp|Hải sản chiên bột, xốt mayo mù tạt; phải xác định lượng bột sử dụng theo gói thực tế.
039|MON_TINH_BOT|Chảo,Bếp|Mì ghi đã ngâm, xốt có dầu hào và nước đo gram; không coi 200g mì đã ngâm là 200g mì khô.
040|MON_TINH_BOT|Chảo,Bếp|Bánh đa ngâm mềm; nấm mèo khô/ngâm cần ghi rõ; sa tế dùng lúc ướp lẫn xào.
041|KHO|Nồi,Bếp|Kho cá với nước kim chi trước, phần củ cho sau; tránh cộng hai lần nguyên liệu nước kim chi nếu cùng gói.
042|MON_TINH_BOT|Lò vi sóng,Chảo,Bếp|Nhân được làm chín bằng lò vi sóng trước khi bọc xôi chiên; xốt chấm có mayo/tương xí muội.
043|KHO|Nồi,Bếp|Cà chua chia phần băm và múi cau từ ba trái; nước mắm dùng ướp và kho, không chỉ một lần.
044|KHO|Nồi,Bếp|Cá kho cùng cải đã xào; tổng đường/nước mắm có nhiều lần nêm cần đối chiếu.
045|KHO|Nồi đất chịu nhiệt,Bếp|Mía lót đáy, cá giữ đầu theo hướng dẫn; giá cá tươi không được lấy giá cá một nắng.
046|CANH|Nồi,Bếp|Gà nửa con cần trọng lượng tham khảo; măng chua và lá giang đều có trong món.
047|XAO|Nồi,Chảo,Bếp|Sò lông 1kg nguyên vỏ được tách thịt; nấm linh chi một gói phải chọn đúng khối lượng gói.
048|KHO|Chảo,Bếp|Danh sách ghi nửa chén nước dừa nhưng bước nấu ghi một chén; cần đối chiếu nguồn khác.
049|XAO|Chảo,Bếp|Hải sản và giá xào theo đợt rồi gộp; có giấm/rượu/bột năng trong cách làm, không chỉ danh sách chính.
050|CANH|Nồi,Bếp|Món có tép và nước mắm nên không chay; nước cốt me không được coi là khối lượng me nguyên trái.
051|KHAC|Lò nướng|Vịt nguyên con rút xương trước nướng; chanh 1M ở danh sách nhưng 1m ở bước ướp cần đối chiếu.
052|XAO|Chảo,Bếp|Câu phi tỏi rồi ướp bò cần kiểm tra thứ tự; cần ta khác cần tây, không gộp mã vì tên gần.
053|MON_NUOC|Nồi,Bếp|Toàn bộ đạm, nước dùng, hạt nêm và nước mắm đều được ghi loại chay; phải chọn đúng sản phẩm chay.
054|KHAC|Nồi đất chịu nhiệt,Lò nướng,Chảo,Bếp|Gà chiên trước, sau đó đậy nồi đất và đưa vào lò; không đổi thành nấu trực tiếp trên bếp.
055|MON_TINH_BOT|Chảo,Bếp|Có hành tây và mayo trong bước nấu nhưng thiếu lượng hành tây; đây không chỉ là một loại gia vị khô.
056|MON_TINH_BOT|Nồi,Chảo,Bếp|Lạp xưởng, tôm và trứng được xử lý riêng; cơm chín không đồng nhất với khối lượng gạo.
057|CANH|Nồi,Bếp|Cá khoai cho sau khi lá giang và rau đã tạo nước canh; giữ bước tắt khi cá chín, không dùng công thức hầm cá lâu.
058|CHIEN_RAN|Chảo,Bếp|Bột gói chia áo khô và bột ướt; không tính hai gói cho cùng tổng bột.
059|KHAC|Nồi chiên không dầu|Nguồn khai 0 người; không suy số người từ 500g sườn hoặc số khúc.
060|KHAC|Nồi chiên không dầu|Trứng có trong thành phần/cách dùng nhưng chưa có bước làm chín rõ; cần đối chiếu phần này trước biên soạn.
061|KHAC|Chảo,Bếp,Nồi chiên không dầu|Nguồn khai 0 người; croutons có bước nướng, mayonnaise ướp và chấm khác phần.
062|MON_TINH_BOT|Chảo,Bếp|Phở nhúng bột/trứng chiên giòn rồi phủ bò rau; xốt chia một phần xào bò, phần còn lại hoàn thiện.
063|MON_TINH_BOT|Chảo,Bếp|Tỏi 2M ở danh sách khác hai lần 1m ở bước xào; phải chốt từ nguồn, không tự cộng cả ba giá trị.
064|MON_TINH_BOT|Chảo,Bếp|Hủ tiếu là loại tươi, thịt/tép xào riêng rồi trộn sợi; dầu/nước tương xuất hiện cả quy đổi và bước làm.
065|CHIEN_RAN|Chảo,Bếp|Cánh gà chiên gói bột bơ tỏi, salad xoài và xốt là phần ăn kèm cần ghi phạm vi.
066|KHAC|Chảo,Bếp|Đậu hũ xốt có thịt heo, không phải chay; nước tương và xốt có lượng gram ở bước pha.
067|MON_TINH_BOT|Nồi cơm điện|Gạo là gạo chưa nấu, nấu chung thịt và rau; lượng nước nấu và nhánh dụng cụ cần biên soạn rõ.
068|MON_TINH_BOT|Chảo,Bếp|Tên món là cơm thịt nhưng cơm chỉ ghi ăn kèm không có lượng; không tính tổng phần cơm bằng giá thịt đơn thuần.
069|MON_TINH_BOT|Chảo,Bếp|Bốn trứng chia cho cơm và lớp phủ; không lấy một trứng chiên cơm rồi cộng thêm cả bốn trứng.
070|MON_TINH_BOT|Chảo,Bếp|Gia vị lẩu Thái dùng nêm cơm; tôm bóc vỏ và lượng dầu 30g phải được tính đúng trạng thái.
071|MON_TINH_BOT|Nồi,Chảo,Bếp|Danh sách ghi hai trứng nhưng bước nấu có một trứng trộn cơm và hai trứng còn lại; mâu thuẫn lượng chính.
072|CANH|Nồi,Bếp|Trứng cút đập trực tiếp nấu canh, không lấy lượng/giá trứng cút đã luộc bóc vỏ thay thế.
073|CANH|Nồi,Bếp|Đậu phộng 100g ở danh sách khác 20g trong bước xốt, mỡ 100g khác 30g; cần nguồn đối chiếu để chốt.
074|CANH|Nồi,Chảo,Bếp|Nguồn khai 0 người; tôm càng có khối lượng và số con nhưng không suy thành khẩu phần.
075|CHIEN_RAN|Chảo,Bếp|Dùng phi lê cá, rau áo lòng trắng rồi bột; không lấy giá cá nguyên con áp thẳng cho phi lê.
076|MON_TINH_BOT|Chảo,Bếp|Bún ăn cùng chả hến chiên và nước chấm; đường trong chả và nước chấm cần gộp đúng phần.
077|MON_TINH_BOT|Nồi chiên không dầu|Sandwich có trong thao tác tạo hình nhưng không có lượng bánh mì trong danh sách nguyên liệu.
078|MON_TINH_BOT|Chảo,Bếp|Bò, xúc xích và trứng làm trên chảo, có bánh mì; không coi cả phần ăn chỉ là bò xào.
079|XAO|Nồi,Chảo,Bếp|Tôm sú khác tôm viên, nước dừa nửa chén ở danh sách khác tổng 3M trong bước xào cần đối chiếu.
080|CANH|Nồi,Bếp|Nguồn khai 0 người; dưa cải chỉ lấy cọng, không tự dùng nguyên gói cải chua cho lượng phần cọng.
081|MON_TINH_BOT|Chảo,Bếp|Cơm chia tám viên rồi hai nhóm topping; không gán mỗi viên đủ toàn bộ topping.
082|MON_TINH_BOT|Nồi,Chảo,Bếp|Nguồn khai 0 người; đoạn áp chảo cá lặp ở hai phần, không cộng đôi cá/bơ; cần làm rõ lượng mì trước/sau luộc.
083|CHIEN_RAN|Chảo,Bếp|Nguồn khai 0 người; xốt có mayonnaise ở bước trộn dù không nằm trong danh sách JSON-LD.
084|CHIEN_RAN|Chảo,Bếp|Cá chiên bột và nước chấm me riêng; lá cà ri và húng quế là nhánh thay thế, không tự cộng cả hai.
085|MON_TINH_BOT|Nồi,Chảo,Bếp|Lòng chần sạch rồi xào riêng; nấm ghi luộc chín nhưng bước sơ chế ghi ngâm nở, cần chốt trạng thái.
086|CHIEN_RAN|Chảo,Bếp|Nguồn ghi lát củ sen 20mm; phải đối chiếu video/nguồn khác trước tự sửa thành 2mm.
087|CANH|Nồi,Bếp|Cánh gà chần trước rồi nấu với gừng, cà rốt, cải; muối chần và muối nêm cần nêu cách tính.
088|CANH|Nồi,Bếp|Cá hú ướp gia vị lẩu Thái rồi nấu; không suy gia vị còn lại bằng một gói nếu chưa chốt quy cách gói.
089|MON_TINH_BOT|Nồi,Chảo,Bếp|Mì ghi đã luộc 350g; tôm đếm theo cỡ; trứng bám sợi mì, không tự đổi 350g sang mì khô.
090|XAO|Chảo,Bếp|Củ cải mài chia phần ướp thịt và nước chấm; mè có trong xốt và phần rắc, cần tránh cộng lặp.
091|MON_TINH_BOT|Chảo,Bếp|Bột chiên có phần còn lại nhưng chưa rõ tổng lượng, xúc xích chưa rõ sản phẩm; không tự xác định là chay.
092|CHIEN_RAN|Nồi,Chảo,Bếp|Khổ qua ăn kèm để lạnh, cá chiên; giấm và bột chiên xuất hiện trong bước nấu cần bổ sung.
093|KHO|Nồi,Chảo,Bếp|Gói xốt thịt kho chia ướp và rim; hạt đác chần rồi dùng, không cộng thêm một gói cho phần còn lại.
094|XAO|Nồi,Chảo,Bếp|Có thịt ba rọi và mắm ruốc dù tên chính là rau muống; không xếp chay.
095|CHIEN_RAN|Chảo,Bếp|Sườn ướp soda rồi chiên bột; cần lượng bột theo gói và ghi cơ sở ước lượng dầu chiên.
096|LUOC_HAP|Chảo,Bếp,Xửng hấp|Quả bí làm vỏ nồi và 150g bí trong nhân có thể là hai phần; không tự coi phần vỏ không phát sinh lượng/chi phí.
"""

HOLDS = {
    "022": "MISSING_MAIN_INGREDIENT_QUANTITY",
    "024": "COMPOSITE_PLATE_SCOPE_AND_PRODUCT_PACK",
    "029": "PREPARATION_SECTION_DUPLICATES_SERVING_TEXT",
    "048": "COCONUT_WATER_AMOUNT_CONFLICT",
    "051": "LEMON_JUICE_UNIT_CONFLICT",
    "052": "METHOD_SEQUENCE_NEEDS_CONFIRMATION",
    "055": "ONION_QUANTITY_MISSING",
    "059": "SOURCE_YIELD_ZERO",
    "060": "EGG_PREPARATION_NOT_EXPLICIT",
    "061": "SOURCE_YIELD_ZERO",
    "063": "GARLIC_AMOUNT_UNIT_CONFLICT",
    "068": "RICE_QUANTITY_MISSING_FOR_COMPOSITE_DISH",
    "071": "EGG_COUNT_CONFLICT",
    "073": "PEANUT_AND_FAT_AMOUNT_CONFLICT",
    "074": "SOURCE_YIELD_ZERO",
    "077": "BREAD_QUANTITY_MISSING",
    "079": "COCONUT_WATER_AMOUNT_CONFLICT",
    "080": "SOURCE_YIELD_ZERO",
    "082": "SOURCE_YIELD_ZERO_AND_REPEATED_PREPARATION",
    "083": "SOURCE_YIELD_ZERO",
    "085": "MUSHROOM_PREPARATION_STATE_NEEDS_CONFIRMATION",
    "086": "LOTUS_SLICE_THICKNESS_NEEDS_CONFIRMATION",
    "091": "BATTER_TOTAL_AND_SAUSAGE_IDENTITY_MISSING",
}


def main():
    sources = json.loads((ROOT / "docs/05-data/recipe-expansion-71-research.json").read_text(encoding="utf8"))["recipes"]
    content = json.loads((ROOT / "docs/05-data/recipe-expansion-71-content-recheck.json").read_text(encoding="utf8"))["recipes"]
    visible = {r["id"]: r for r in content}
    reviews = {}
    for line in REVIEWS.strip().splitlines():
        ordinal, kind, tools, note = line.split("|", 3)
        reviews["RC-" + ordinal] = {"loaiMon_proposed": kind, "tools_proposed_names": tools.split(","), "review_note": note}
    assert len(reviews) == len(sources) == 96
    records = []
    for source in sources:
        identity = source["id"]
        record = reviews[identity]
        record.update({"id": identity, "name": source["name"], "url": source["url"], "source_yield": source["source_yield"], "review_scope": "Desk review of source ingredient list, visible extra product lines, preparation, cooking, serving and tips; not a cooking trial", "visible_extra_product_lines": visible[identity]["visible_ingredient_lines_absent_from_jsonld"], "extra_product_line_policy": "A promotional/product link alone is not evidence to add an ingredient; reconcile with actual preparation and serving", "loaiChayMan_proposed": "CHAY" if identity == "RC-053" else (None if identity in {"RC-077", "RC-091"} else "MAN"), "buaAn_proposed": ["SANG", "TRUA", "TOI"] if record["loaiMon_proposed"] in {"MON_NUOC", "MON_TINH_BOT"} else ["TRUA", "TOI"], "mapping_status": "EDITORIAL_PROPOSAL_NOT_DATABASE_APPLIED", "specific_source_issue": HOLDS.get(identity[-3:]), "remaining_for_all": ["Compose full ingredient totals without duplicated steps", "Record reference seasoning amounts/ingredient-specific conversion estimates", "Match actual catalog ingredient IDs and price SKU/form", "Select real tool IDs and verify source-specific equipment", "Service/rollback/snapshot/money tests with the final seed data"], "ready_to_seed": False})
        records.append(record)
    summary = {"source_recipe_desk_reviews": len(records), "source_specific_followup_records": sum(bool(r["specific_source_issue"]) for r in records), "proposed_type_counts": dict(Counter(r["loaiMon_proposed"] for r in records)), "proposed_diet_counts": dict(Counter(r["loaiChayMan_proposed"] or "UNRESOLVED" for r in records)), "cost_certified_recipes": 0, "seeded": 0, "database_writes": 0, "classification_status": "Editorial proposals, not published classifications and not SRS quotations"}
    (ROOT / "docs/05-data/recipe-source-desk-review-20261106.json").write_text(json.dumps({"summary": summary, "recipes": records}, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
