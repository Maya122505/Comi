"""Check actual downloaded source files, without database writes."""

import hashlib
import json
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
data = json.loads((root / "docs/05-data/recipe-expansion-71-research.json").read_text(encoding="utf8"))
rows = data["recipes"]
assert len(rows) >= 71
assert len({r["url"] for r in rows}) == len(rows)
assert len({r["name"].casefold() for r in rows}) == len(rows)
for r in rows:
    page = (root / ".tmp/recipe-expansion-20261106" / (r["page_sha256"] + ".html")).read_bytes()
    assert hashlib.sha256(page).hexdigest() == r["page_sha256"]
    assert r["source_ingredients"] and r["source_method"] and not r["ready_to_seed"]
positive = [r for r in rows if re.fullmatch(r"[1-9]\d* người", str(r["source_yield"]))]
assert len(positive) >= 71
audit = {
    "fresh_source_count": len(rows),
    "page_hash_checks_passed": len(rows),
    "positive_declared_yield": len(positive),
    "nonpositive_or_unknown_yield": len(rows) - len(positive),
    "recipes_with_unnumbered_ingredient_lines": sum(bool(r["ingredient_lines_without_numeric_amount"]) for r in rows),
    "recipes_with_fraction_tokens_in_method": sum(bool(r["fraction_tokens_in_method"]) for r in rows),
    "cost_certified": 0,
    "database_writes": 0,
    "status": "SOURCE_COLLECTION_PASS; CULINARY_AND_COST_READINESS_NOT_CERTIFIED",
}
(root / "docs/04-testing/recipe-expansion-71-source-audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
lines = [
    "# Bổ sung 71 món — hồ sơ nguồn ngày 06/11/2026",
    "",
    "> Quyết định mới đã cho phép quy đổi gần đúng và lượng gia vị tham khảo: xem docs/01-analysis/recipe-estimates-policy-20261106.md. Điều kiện exact tuyệt đối bên dưới là lịch sử nghiên cứu. Báo cáo mới nhất: catalog-all-requirements-audit-20261106.md.",
    "",
    "**Chưa hoàn thành nạp món vào kho.** Đã tải mới 96 trang, loại trùng tên với 29 món hiện hành. Chưa chứng nhận chi phí cho món mới; không ghi Database, không migration, không dùng lại bộ seed giả định.",
    "",
    "## Kết quả kiểm tra dữ liệu nguồn",
    "",
    "```json", json.dumps(audit, ensure_ascii=False, indent=2), "```",
    "",
    "Kiểm tra trên chỉ chứng minh thu thập dữ liệu. Chưa rà soát thủ công đầy đủ hoặc nấu thử 96 món. Dòng không số lượng trong metadata có thể có lượng ở bước nấu; không tự kết luận tất cả đều thiếu. Phân số trong văn bản cũng cần kiểm tra ngữ cảnh.",
    "",
    "## 71 ứng viên có khẩu phần nguồn dương",
    "",
    "| ID | Món | Khẩu phần nguồn | Nguồn |",
    "|---|---|---|---|",
]
for r in positive[:71]:
    lines.append(f"| {r['id']} | {r['name']} | {r['source_yield']} | [Công thức]({r['url']}) |")
lines += [
    "",
    "## Điều kiện còn thiếu trước khi nạp",
    "",
    "1. Đối chiếu tất cả nguyên liệu trong bước nấu, không chỉ JSON-LD. Xác minh lượng gia vị, thành phần ăn kèm và khẩu phần.",
    "2. Kiểm tra lượng một người lưu chính xác ở DECIMAL(18,3). Không tự làm tròn lượng hoặc đoán quy đổi.",
    "3. Gắn giá web đúng mặt hàng/quy cách và căn cứ quy đổi riêng. Không mặc định g=ml hoặc mọi quả/chén/muỗng giống nhau.",
    "4. Rà soát loại món, Chay/Mặn, dụng cụ và bữa phù hợp theo thực tế công thức.",
    "5. Chỉ seed món vượt đủ điều kiện; kiểm thử service, rollback, snapshot và tổng tiền; ghi nhận ID mới và bảo toàn dữ liệu cũ.",
    "",
    "Ví dụ RC-003 Canh Mồng Tơi Tôm Bắp cho 4 người: phần sơ chế ghi tiêu 1/3 muỗng cà phê. Chia 4 là 1/12 muỗng, không lưu chính xác ở scale 3 trong cùng đơn vị. Chưa có căn cứ để tự đổi gram hoặc cắt còn 0,083. Không được điền 0 hay đặt lượng giả để qua validation.",
    "",
    "Nguồn đầy đủ theo từng món: recipe-expansion-71-research.json. Giá tham khảo mới: recipe-expansion-price-evidence-20261106.md. Đây là staging nghiên cứu, KHÔNG phải input seeding. 29 món cũ chưa được chứng nhận fidelity nhờ đợt nghiên cứu này.",
    "",
    "Ruff script thu thập PASS. Lần kiểm tra qua stdin trong sandbox đã bị ngắt vì không trả kết quả, không tính PASS. Script audit chạy lại có kết quả JSON riêng. Không chạy full regression vì chưa thay runtime/Database.",
    "",
    "## Bổ sung kiểm tra HTML đầy đủ",
    "",
    "Xem recipe-expansion-71-recheck-report.md và recipe-expansion-71-content-recheck.json: recheck 96 trang, phát hiện dòng gia vị ngoài JSON-LD, tab Muỗng/Gram không cung cấp thêm quy đổi; có đối chiếu chi tiết RC-003/007/066 và giá muối hết hàng. Audit metadata ở trên vẫn chỉ là kiểm tra thu thập, không thay kết quả đối chiếu nội dung.",
]
(root / "docs/05-data/recipe-expansion-71-review.md").write_text("\n".join(lines) + "\n", encoding="utf8")
print(json.dumps(audit, ensure_ascii=False))
