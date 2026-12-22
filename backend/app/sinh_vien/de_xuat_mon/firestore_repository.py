"""Firestore read models for student proposals."""

# ruff: noqa: E701, E702, E501
import datetime as dt
import json
from decimal import Decimal
from fractions import Fraction

from google.cloud import firestore
from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.chon_mon import loai_mon as dish_types
from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.firebase import legacy_document_id, transaction_snapshot
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.sinh_vien.de_xuat_mon.dich_vu import DichVuDeXuatMon


class FirestoreProposalRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)

    def options(self):
        snapshot = self.client.collection("catalog_detail_index").document("current").get()
        if not snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục.")
        data = snapshot.to_dict()
        units = {row["maDonVi"]: row["kyHieu"] for row in data.get("units", [])}
        tools = self.client.collection("catalog_profile_index").document("tools").get()
        if not tools.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải dụng cụ.")
        return {
            "ingredients": [
                dict(
                    maNguyenLieu=row["maNguyenLieu"],
                    tenNguyenLieu=row["tenNguyenLieu"],
                    duongDanAnh=row.get("duongDanAnh"),
                    units=[
                        dict(maDonVi=unit["maDonVi"], kyHieu=units[unit["maDonVi"]])
                        for unit in row.get("donViQuyDoi", [])
                    ],
                )
                for row in sorted(data.get("ingredients", []), key=lambda row: row["maNguyenLieu"])
                if row.get("trangThai") == "DANG_SU_DUNG"
            ],
            "tools": [
                dict(maDungCu=row["maDungCu"], tenDungCu=row["tenDungCu"])
                for row in sorted(tools.to_dict()["items"], key=lambda row: row["maDungCu"])
                if row.get("trangThai") == "DANG_SU_DUNG"
            ],
        }

    def quote(self, lines, people=1):
        snapshot = self.client.collection("catalog_detail_index").document("current").get()
        if not snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục.")
        return self._quote_with_catalog(lines, people, snapshot.to_dict())

    @staticmethod
    def _quote_with_catalog(lines, people, catalog):
        normalized = DichVuDeXuatMon.thanh_phan_mot_nguoi(lines, people)
        ingredients = {row["maNguyenLieu"]: row for row in catalog["ingredients"]}

        def total(entries):
            costs, seen, complete = [], set(), True
            for line in entries:
                identity = line.get("maNguyenLieu")
                if identity is not None:
                    if identity in seen:
                        raise AuthError(
                            422,
                            "DUPLICATE_INGREDIENT",
                            "Vui lòng gộp nguyên liệu có sẵn bị trùng vào một dòng; không tự cộng khác đơn vị.",
                        )
                    seen.add(identity)
                    ingredient = ingredients.get(identity)
                    factors = {
                        row["maDonVi"]: Fraction(str(row["heSoQuyDoi"]))
                        for row in (ingredient or {}).get("donViQuyDoi", [])
                    }
                    if (
                        not ingredient
                        or ingredient.get("trangThai") != "DANG_SU_DUNG"
                        or line["maDonVi"] not in factors
                    ):
                        raise AuthError(
                            422,
                            "INVALID_INGREDIENT_UNIT",
                            "Nguyên liệu hoặc đơn vị không còn hợp lệ trong danh mục.",
                        )
                    source = factors[line["maDonVi"]]
                    price_factor = factors.get(ingredient.get("maDonViTinhGia"))
                    price = ingredient.get("giaThamChieu")
                    if (
                        price is None
                        or Fraction(str(price)) <= 0
                        or source <= 0
                        or price_factor is None
                        or price_factor <= 0
                        or factors.get(ingredient.get("maDonViChuan")) != 1
                    ):
                        complete = False
                        continue
                    cost = Fraction(line["soLuong"]) * source * Fraction(str(price)) / price_factor
                else:
                    name = DichVuDeXuatMon.do_dai_utf16(line["tenNguyenLieuMoi"], 200)
                    DichVuDeXuatMon.do_dai_utf16(line["tenDonViDeXuat"], 200)
                    try:
                        key = QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(name)
                    except ValueError:
                        raise AuthError(
                            422, "INVALID_NEW_INGREDIENT", "Tên nguyên liệu mới không hợp lệ."
                        ) from None
                    if any(
                        row["tenNguyenLieu"] == key and row.get("trangThai") != "RIENG_TU"
                        for row in ingredients.values()
                    ):
                        raise AuthError(
                            422,
                            "EXISTING_INGREDIENT_REQUIRED",
                            "Nguyên liệu đã có trong danh mục. Vui lòng chọn từ danh mục thay vì nhập tên mới.",
                        )
                    cost = Fraction(line["soLuong"]) * Fraction(line["giaUocTinh"])
                costs.append((2 * cost.numerator + cost.denominator) // (2 * cost.denominator))
            return str(sum(costs)) if complete else None

        per_person, whole = total(normalized), total(lines)
        return dict(
            tongDuKien=per_person,
            complete=per_person is not None,
            message=None
            if per_person is not None
            else "Chưa đủ dữ liệu để tính tổng chi phí dự kiến. Quản trị viên sẽ chuẩn hóa thông tin khi xét duyệt.",
            soNguoiCongThuc=people,
            donViKhauPhan="1 người",
            tongCaCongThuc=whole,
        )

    def submit_pending(self, account_id, payload):
        lines = DichVuDeXuatMon.thanh_phan_mot_nguoi(
            payload["ingredients"], payload.get("soNguoiCongThuc", 1)
        )
        dish_type = payload.get("loaiMon")
        if dish_type is not None and dish_type not in dish_types.TYPES:
            raise AuthError(422, "INVALID_DISH_TYPE", "Loại món không hợp lệ.")

        name = DichVuDeXuatMon.do_dai_utf16(payload["tenMon"], 200)
        recipe = NoiDungCongThuc.cac_truong(payload)
        instructions = recipe["huongDanCheBien"]
        if not instructions:
            raise AuthError(422, "MISSING_INSTRUCTIONS", "Vui lòng bổ sung các bước chế biến.")
        if (
            len(set(payload["dungCu"])) != len(payload["dungCu"])
            or len(set(payload["buaAn"])) != len(payload["buaAn"])
        ):
            raise AuthError(422, "DUPLICATE_OPTIONS", "Lựa chọn bữa hoặc dụng cụ bị trùng.")

        tools_snapshot = self.client.collection("catalog_profile_index").document("tools").get()
        if not tools_snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục dụng cụ.")
        active_tools = {
            row["maDungCu"]
            for row in tools_snapshot.to_dict().get("items", [])
            if row.get("trangThai") == "DANG_SU_DUNG"
        }
        if not set(payload["dungCu"]) <= active_tools:
            raise AuthError(
                422, "INVALID_TOOLS", "Dụng cụ không còn hợp lệ. Vui lòng chọn lại."
            )

        new_tools = [
            DichVuDeXuatMon.do_dai_utf16(value, 200)
            for value in payload.get("dungCuMoi", [])
        ]
        if not payload["dungCu"] and not new_tools:
            raise AuthError(
                422, "TOOL_REQUIRED", "Vui lòng chọn hoặc đề xuất ít nhất một dụng cụ."
            )
        normalized_tools = [
            QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(value) for value in new_tools
        ]
        if len(set(normalized_tools)) != len(normalized_tools):
            raise AuthError(422, "DUPLICATE_NEW_TOOLS", "Tên dụng cụ đề xuất bị trùng.")

        quote = self.quote(lines)
        private_ready = bool(dish_type and quote["complete"])

        stored_lines = []
        for line in lines:
            stored = dict(line)
            stored["soLuong"] = format(Decimal(line["soLuong"]).quantize(Decimal("0.001")), "f")
            if line.get("giaUocTinh") is not None:
                stored["giaUocTinh"] = format(
                    Decimal(line["giaUocTinh"]).quantize(Decimal("0.01")), "f"
                )
            stored_lines.append(stored)

        identity_ref = self.client.collection("migration_meta").document("proposal_sequence")
        initial_next_id = None
        if not identity_ref.get().exists:
            existing_ids = []
            for snapshot in self.client.collection("legacy_DeXuatMon").stream():
                existing_id = snapshot.to_dict().get("maDeXuat")
                if type(existing_id) is not int or existing_id <= 0:
                    raise RuntimeError("Invalid existing proposal ID")
                existing_ids.append(existing_id)
            initial_next_id = max(existing_ids, default=0) + 1

        data = {
            "maNguoiGui": account_id,
            "maNguoiDuyet": None,
            "tenMon": name,
            "loaiChayMan": payload["loaiChayMan"],
            **recipe,
            "duongDanAnh": payload.get("duongDanAnh"),
            "trangThaiDuyet": "CHO_DUYET",
            "lyDoTuChoi": None,
            "maPhienBanSauDuyet": None,
            "ingredients": stored_lines,
            "tools": list(payload["dungCu"]),
            "dungCuMoi": new_tools,
            "meals": list(payload["buaAn"]),
            "loaiMon": dish_type,
            "tongTienUocTinh": quote["tongDuKien"],
        }
        def encode(value):
            if isinstance(value, Decimal):
                return str(value)
            if isinstance(value, dict):
                return {key: encode(item) for key, item in value.items()}
            if isinstance(value, list):
                return [encode(item) for item in value]
            return value

        data = encode(data)
        if len(json.dumps(data, ensure_ascii=False).encode("utf-8")) > 900_000:
            raise AuthError(422, "PROPOSAL_TOO_LARGE", "Đề xuất vượt giới hạn lưu trữ.")

        dish_sequence_ref = self.client.collection("migration_meta").document("dish_sequence")
        version_sequence_ref = self.client.collection("migration_meta").document("version_sequence")
        dish_index_ref = self.client.collection("catalog_dish_index").document("current")
        version_index_ref = self.client.collection("catalog_version_index").document("current")
        if private_ready:
            initial_dish = initial_version = 1
            if not dish_sequence_ref.get().exists or not version_sequence_ref.get().exists:
                existing_dishes = [snap.to_dict() for snap in self.client.collection("dishes").stream()]
                initial_dish = max((row["maMon"] for row in existing_dishes), default=0) + 1
                initial_version = max((version["maPhienBan"] for row in existing_dishes for version in row.get("phienBan", [])), default=0) + 1
        needs_private_resources = private_ready and (new_tools or any(line.get("maNguyenLieu") is None for line in lines))
        if needs_private_resources:
            groups = sorted([snap.to_dict() for snap in self.client.collection("ingredient_groups").stream()], key=lambda row: row["maNhom"])

        @firestore.transactional
        def save(transaction):
            sequence = transaction_snapshot(transaction, identity_ref)
            if sequence.exists:
                identity = sequence.to_dict().get("next_id")
                if type(identity) is not int or identity <= 0:
                    raise RuntimeError("Invalid proposal sequence")
            else:
                identity = initial_next_id
                if type(identity) is not int or identity <= 0:
                    raise RuntimeError("Proposal sequence was removed during allocation")

            proposal_ref = self.client.collection("legacy_DeXuatMon").document(
                legacy_document_id(identity)
            )
            if transaction_snapshot(transaction, proposal_ref).exists:
                raise RuntimeError("Proposal sequence collides with an existing ID")
            private_dish_id = None
            if private_ready:
                dish_sequence = transaction_snapshot(transaction, dish_sequence_ref)
                version_sequence = transaction_snapshot(transaction, version_sequence_ref)
                dish_index_snapshot = transaction_snapshot(transaction, dish_index_ref)
                version_index_snapshot = transaction_snapshot(transaction, version_index_ref)
                if not dish_index_snapshot.exists or not version_index_snapshot.exists:
                    raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục món ăn.")
                private_dish_id = max(initial_dish, dish_sequence.to_dict().get("next_id", 1) if dish_sequence.exists else 1)
                version_id = max(initial_version, version_sequence.to_dict().get("next_id", 1) if version_sequence.exists else 1)
                dish_ref = self.client.collection("dishes").document(str(private_dish_id))
                if transaction_snapshot(transaction, dish_ref).exists:
                    raise AuthError(409, "DISH_SEQUENCE_CONFLICT", "Vui lòng thử lại thao tác gửi đề xuất.")
                tools_by_id = {row["maDungCu"]: row["tenDungCu"] for row in tools_snapshot.to_dict()["items"]}
                resolved = [dict(line) for line in stored_lines]
                resolved_tools = list(payload["dungCu"])
                if needs_private_resources:
                    catalog_ref = self.client.collection("catalog_detail_index").document("current")
                    catalog = transaction_snapshot(transaction, catalog_ref).to_dict()
                    ingredient_sequence = self.client.collection("migration_meta").document("ingredient_sequence")
                    tool_sequence = self.client.collection("migration_meta").document("tool_sequence")
                    unit_sequence = self.client.collection("migration_meta").document("unit_sequence")
                    ing_counter = transaction_snapshot(transaction, ingredient_sequence).to_dict() or {}
                    tool_counter = transaction_snapshot(transaction, tool_sequence).to_dict() or {}
                    unit_counter = transaction_snapshot(transaction, unit_sequence).to_dict() or {}
                    next_ing = max(ing_counter.get("next_id", 1), max((int(row["maNguyenLieu"][2:]) for row in catalog["ingredients"]), default=0) + 1)
                    next_tool = max(tool_counter.get("next_id", 1), max((row["maDungCu"] for row in catalog.get("tools", []) + tools_snapshot.to_dict()["items"]), default=0) + 1)
                    next_unit = max(unit_counter.get("next_id", 1), max((row["maDonVi"] for row in catalog["units"]), default=0) + 1)
                    if not groups and any(line.get("maNguyenLieu") is None for line in resolved):
                        raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa có nhóm nguyên liệu.")
                    group = next((row["maNhom"] for row in groups if "khác" in row["tenNhom"].casefold()), groups[0]["maNhom"] if groups else None)
                    resource_writes = []
                    for line in resolved:
                        if line.get("maNguyenLieu") is not None:
                            continue
                        unit_name = line["tenDonViDeXuat"].strip()
                        normalized_unit = QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(unit_name)
                        unit = next((row for row in catalog["units"] if any(QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(row[key]) == normalized_unit for key in ("kyHieu", "tenDonVi") if row.get(key))), None)
                        if unit is None:
                            unit = {"maDonVi": next_unit, "tenDonVi": unit_name, "kyHieu": DichVuDeXuatMon.do_dai_utf16(unit_name, 30), "nhomDoLuong": "KHAC"}
                            next_unit += 1
                            catalog["units"].append(unit)
                            resource_writes.append((self.client.collection("units").document(str(unit["maDonVi"])), unit))
                        code = f"NL{next_ing}"
                        next_ing += 1
                        ingredient = {"maNguyenLieu": code, "maNhom": group, "maDonViChuan": unit["maDonVi"], "maDonViTinhGia": unit["maDonVi"], "tenNguyenLieu": line["tenNguyenLieuMoi"].strip(),
                                      "giaThamChieu": line["giaUocTinh"], "trangThai": "RIENG_TU", "duongDanAnh": line.get("duongDanAnh"), "maDeXuatNguon": identity,
                                      "donViQuyDoi": [{"maDonVi": unit["maDonVi"], "heSoQuyDoi": "1"}]}
                        catalog["ingredients"].append(ingredient)
                        resource_writes.append((self.client.collection("ingredients").document(code), ingredient))
                        line.update(maNguyenLieu=code, maDonVi=unit["maDonVi"])
                    for tool_name in new_tools:
                        tool = {"maDungCu": next_tool, "tenDungCu": tool_name, "trangThai": "RIENG_TU", "maDeXuatNguon": identity}
                        catalog.setdefault("tools", []).append(tool)
                        resource_writes.append((self.client.collection("tools").document(str(next_tool)), tool))
                        tools_by_id[next_tool] = tool_name
                        resolved_tools.append(next_tool)
                        next_tool += 1
                    if len(json.dumps(catalog, ensure_ascii=False, default=str).encode("utf-8")) > 900_000:
                        raise AuthError(503, "CATALOG_INDEX_LIMIT", "Danh mục Firestore vượt giới hạn cập nhật an toàn.")
                    for ref, resource in resource_writes:
                        transaction.set(ref, resource)
                    transaction.set(catalog_ref, catalog)
                    transaction.set(ingredient_sequence, {"next_id": next_ing})
                    transaction.set(tool_sequence, {"next_id": next_tool})
                    transaction.set(unit_sequence, {"next_id": next_unit})
                version = encode({"maPhienBan": version_id, "maMon": private_dish_id,
                    "tenMon": name, "loaiMon": dish_type, "loaiChayMan": payload["loaiChayMan"],
                    **recipe, "duongDanAnh": payload.get("duongDanAnh"), "trangThaiPhienBan": "HIEU_LUC",
                    "ngayTao": dt.datetime.now(dt.timezone.utc).isoformat(),
                    "nguyenLieu": [{key: line[key] for key in ("maNguyenLieu", "maDonVi", "soLuong")} for line in resolved],
                    "dungCu": [{"maDungCu": tool, "tenDungCuChot": tools_by_id[tool]} for tool in resolved_tools],
                    "buaPhuHop": [{"loaiBua": meal} for meal in payload["buaAn"]]})
                dish_index = dish_index_snapshot.to_dict()
                version_index = version_index_snapshot.to_dict()
                dish_index["items"].append({key: version.get(key) for key in ("maMon", "maPhienBan", "tenMon", "loaiChayMan", "loaiMon", "duongDanAnh", "calo", "mucTieuDinhDuong")} | {"trangThai": "RIENG_TU", "ownerAccountId": account_id})
                dish_index["items"].sort(key=lambda row: row["maMon"])
                version_index["versions"][str(version_id)] = version
                if any(len(json.dumps(value, ensure_ascii=False, default=str).encode("utf-8")) > 900_000 for value in (dish_index, version_index)):
                    raise AuthError(503, "CATALOG_INDEX_LIMIT", "Danh mục Firestore vượt giới hạn cập nhật an toàn.")
                transaction.set(dish_ref, {"maMon": private_dish_id, "trangThai": "RIENG_TU", "maDeXuatNguon": identity, "phienBan": [version]})
                transaction.set(dish_index_ref, dish_index)
                transaction.set(version_index_ref, version_index)
                transaction.set(dish_sequence_ref, {"next_id": private_dish_id + 1})
                transaction.set(version_sequence_ref, {"next_id": version_id + 1})
            transaction.set(proposal_ref, {"maDeXuat": identity, **data})
            transaction.set(identity_ref, {"next_id": identity + 1})
            return identity, private_dish_id

        identity, private_dish_id = save(self.client.transaction())
        return {
            "privateReady": private_ready,
            "maMonRieng": private_dish_id,
            "privateMessage": "Món đã có thể được gợi ý riêng cho bạn khi phù hợp hồ sơ." if private_ready else "Món chưa dùng riêng được: cần loại món và nguyên liệu đủ giá, quy đổi.",
            "maDeXuat": identity,
            "trangThai": "CHO_DUYET",
            "quote": quote,
            "message": "Gửi đề xuất thành công! Đang chờ duyệt công khai. " + ("Món đã có thể dùng riêng." if private_ready else "Chưa dùng riêng được: cần loại món và nguyên liệu đủ giá, quy đổi."),
        }

    def history(self, account_id, before=None):
        query = self.client.collection("legacy_DeXuatMon").where(
            filter=FieldFilter("maNguoiGui", "==", account_id)
        )
        rows = [x.to_dict() for x in query.stream()]
        rows.sort(key=lambda x: x.get("maDeXuat", 0), reverse=True)
        if before is not None:
            rows = [x for x in rows if x.get("maDeXuat", 0) < before]
        result = []
        for row in rows[:20]:
            result.append(
                {
                    "maDeXuat": str(row.get("maDeXuat")),
                    "tenMon": row.get("tenMon"),
                    "trangThaiDuyet": row.get("trangThaiDuyet"),
                    "lyDoTuChoi": row.get("lyDoTuChoi"),
                    "loaiMon": row.get("loaiMon"),
                    "loaiChayMan": row.get("loaiChayMan"),
                    "huongDanCheBien": row.get("huongDanCheBien"),
                    "duongDanAnh": row.get("duongDanAnh"),
                    "ingredients": row.get("ingredients", []),
                    "tools": row.get("tools", []),
                    "meals": row.get("meals", []),
                    "tongTienUocTinh": row.get("tongTienUocTinh"),
                }
            )
        return {"items": result, "hasMore": len(rows) > 20}
