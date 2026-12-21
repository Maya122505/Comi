"""Firestore mutations for student-owned private dishes."""

from decimal import Decimal

from google.cloud import firestore

from backend.app.dung_chung.chon_mon import loai_mon as dish_types
from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.firebase import legacy_document_id, transaction_snapshot
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError, DichVuXacThuc
from backend.app.sinh_vien.de_xuat_mon.dich_vu import DichVuDeXuatMon
from backend.app.sinh_vien.de_xuat_mon.firestore_repository import FirestoreProposalRepository


class FirestorePrivateDishRepository:
    def __init__(self, client):
        self.client = client

    def update(self, account_id, dish_id, payload):
        lines = DichVuDeXuatMon.thanh_phan_mot_nguoi(payload["ingredients"], payload.get("soNguoiCongThuc", 1))
        new_tools = [DichVuDeXuatMon.do_dai_utf16(value, 200) for value in payload.get("dungCuMoi", [])]
        if len({QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(value) for value in new_tools}) != len(new_tools):
            raise AuthError(422, "DUPLICATE_NEW_TOOLS", "Tên dụng cụ mới bị trùng.")
        if payload.get("loaiMon") not in dish_types.TYPES:
            raise AuthError(422, "INVALID_DISH_TYPE", "Vui lòng chọn loại món hợp lệ.")
        name = DichVuDeXuatMon.do_dai_utf16(payload["tenMon"], 200)
        recipe = NoiDungCongThuc.cac_truong(payload)
        if not recipe["huongDanCheBien"]:
            raise AuthError(422, "MISSING_INSTRUCTIONS", "Vui lòng bổ sung các bước chế biến.")
        if (not payload["dungCu"] and not new_tools) or len(set(payload["dungCu"])) != len(payload["dungCu"]) or len(set(payload["buaAn"])) != len(payload["buaAn"]):
            raise AuthError(422, "DUPLICATE_OPTIONS", "Kiểm tra lựa chọn bữa hoặc dụng cụ.")
        dish_ref = self.client.collection("dishes").document(str(dish_id))
        index_ref = self.client.collection("catalog_dish_index").document("current")
        versions_ref = self.client.collection("catalog_version_index").document("current")
        sequence = self.client.collection("migration_meta").document("version_sequence")
        initial = max((version["maPhienBan"] for snap in self.client.collection("dishes").stream() for version in snap.to_dict().get("phienBan", [])), default=0) + 1
        groups = sorted([snap.to_dict() for snap in self.client.collection("ingredient_groups").stream()], key=lambda row: row["maNhom"])

        @firestore.transactional
        def save(txn):
            dish = transaction_snapshot(txn, dish_ref).to_dict()
            if not dish or dish.get("trangThai") != "RIENG_TU" or not dish.get("maDeXuatNguon"):
                self._not_found()
            source = transaction_snapshot(txn, self.client.collection("legacy_DeXuatMon").document(legacy_document_id(dish["maDeXuatNguon"]))).to_dict()
            if not source or source["maNguoiGui"] != account_id:
                self._not_found()
            catalog_ref = self.client.collection("catalog_detail_index").document("current")
            catalog = transaction_snapshot(txn, catalog_ref).to_dict() or {}
            tools = transaction_snapshot(txn, self.client.collection("catalog_profile_index").document("tools")).to_dict() or {}
            index = transaction_snapshot(txn, index_ref).to_dict()
            versions = transaction_snapshot(txn, versions_ref).to_dict()
            counter = transaction_snapshot(txn, sequence)
            if index is None or versions is None:
                raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể cập nhật kho món.")
            source_id = dish["maDeXuatNguon"]
            def permitted(row):
                return row.get("trangThai") == "DANG_SU_DUNG" or (row.get("trangThai") == "RIENG_TU" and row.get("maDeXuatNguon") == source_id)
            own_catalog = catalog | {"ingredients": [row | {"trangThai": "DANG_SU_DUNG"} if permitted(row) else row for row in catalog["ingredients"]]}
            FirestoreProposalRepository._quote_with_catalog(lines, 1, own_catalog)
            tool_map = {row["maDungCu"]: row["tenDungCu"] for row in catalog.get("tools", []) + tools.get("items", []) if permitted(row)}
            if not set(payload["dungCu"]) <= tool_map.keys():
                raise AuthError(422, "INVALID_TOOLS", "Dụng cụ không còn hợp lệ.")
            version_id = max(initial, counter.to_dict().get("next_id", 1) if counter.exists else 1)
            resolved = [dict(row) for row in lines]
            resolved_tools = list(payload["dungCu"])
            resource_writes = []
            if new_tools or any(row.get("maNguyenLieu") is None for row in resolved):
                ing_seq = self.client.collection("migration_meta").document("ingredient_sequence")
                tool_seq = self.client.collection("migration_meta").document("tool_sequence")
                unit_seq = self.client.collection("migration_meta").document("unit_sequence")
                next_ing = max((transaction_snapshot(txn, ing_seq).to_dict() or {}).get("next_id", 1), max((int(row["maNguyenLieu"][2:]) for row in catalog["ingredients"]), default=0) + 1)
                next_tool = max((transaction_snapshot(txn, tool_seq).to_dict() or {}).get("next_id", 1), max((row["maDungCu"] for row in catalog.get("tools", []) + tools.get("items", [])), default=0) + 1)
                next_unit = max((transaction_snapshot(txn, unit_seq).to_dict() or {}).get("next_id", 1), max((row["maDonVi"] for row in catalog["units"]), default=0) + 1)
                group = next((row["maNhom"] for row in groups if "khác" in row["tenNhom"].casefold()), groups[0]["maNhom"] if groups else None)
                for line in resolved:
                    if line.get("maNguyenLieu") is not None:
                        continue
                    if group is None:
                        raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa có nhóm nguyên liệu.")
                    label = line["tenDonViDeXuat"].strip()
                    norm = QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(label)
                    unit = next((row for row in catalog["units"] if any(QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(row[key]) == norm for key in ("kyHieu", "tenDonVi") if row.get(key))), None)
                    if unit is None:
                        unit = {"maDonVi": next_unit, "tenDonVi": label, "kyHieu": DichVuDeXuatMon.do_dai_utf16(label, 30), "nhomDoLuong": "KHAC"}
                        next_unit += 1
                        catalog["units"].append(unit)
                        resource_writes.append((self.client.collection("units").document(str(unit["maDonVi"])), unit))
                    code = f"NL{next_ing}"
                    next_ing += 1
                    ingredient = {"maNguyenLieu": code, "maNhom": group, "maDonViChuan": unit["maDonVi"], "maDonViTinhGia": unit["maDonVi"], "tenNguyenLieu": line["tenNguyenLieuMoi"].strip(), "giaThamChieu": str(line["giaUocTinh"]), "trangThai": "RIENG_TU", "duongDanAnh": line.get("duongDanAnh"), "maDeXuatNguon": source_id, "donViQuyDoi": [{"maDonVi": unit["maDonVi"], "heSoQuyDoi": "1"}]}
                    catalog["ingredients"].append(ingredient)
                    resource_writes.append((self.client.collection("ingredients").document(code), ingredient))
                    line.update(maNguyenLieu=code, maDonVi=unit["maDonVi"])
                for tool_name in new_tools:
                    tool = {"maDungCu": next_tool, "tenDungCu": tool_name, "trangThai": "RIENG_TU", "maDeXuatNguon": source_id}
                    catalog.setdefault("tools", []).append(tool)
                    tool_map[next_tool] = tool_name
                    resolved_tools.append(next_tool)
                    resource_writes.append((self.client.collection("tools").document(str(next_tool)), tool))
                    next_tool += 1
                resource_writes.extend([(ing_seq, {"next_id": next_ing}), (tool_seq, {"next_id": next_tool}), (unit_seq, {"next_id": next_unit}), (catalog_ref, catalog)])
            version = {"maPhienBan": version_id, "maMon": dish_id, "tenMon": name, "loaiMon": payload["loaiMon"], "loaiChayMan": payload["loaiChayMan"],
                       **{key: str(value) if isinstance(value, Decimal) else value for key, value in recipe.items()}, "duongDanAnh": payload.get("duongDanAnh"),
                       "trangThaiPhienBan": "HIEU_LUC", "ngayTao": DichVuXacThuc.gio_utc().isoformat(),
                       "nguyenLieu": [{"maNguyenLieu": row["maNguyenLieu"], "maDonVi": row["maDonVi"], "soLuong": str(row["soLuong"])} for row in resolved],
                       "dungCu": [{"maDungCu": tool, "tenDungCuChot": tool_map[tool]} for tool in resolved_tools], "buaPhuHop": [{"loaiBua": kind} for kind in payload["buaAn"]]}
            dish["phienBan"] = [row | {"trangThaiPhienBan": "HET_HIEU_LUC"} if row.get("trangThaiPhienBan") == "HIEU_LUC" else row for row in dish["phienBan"]] + [version]
            index["items"] = [row for row in index["items"] if row["maMon"] != dish_id] + [{key: version.get(key) for key in ("maMon", "maPhienBan", "tenMon", "loaiChayMan", "loaiMon", "duongDanAnh", "calo", "mucTieuDinhDuong")} | {"trangThai": "RIENG_TU", "ownerAccountId": account_id}]
            versions["versions"][str(version_id)] = version
            import json
            if any(len(json.dumps(value, ensure_ascii=False, default=str).encode("utf-8")) > 900_000 for value in (catalog, dish, index, versions)):
                raise AuthError(503, "CATALOG_INDEX_LIMIT", "Danh mục Firestore vượt giới hạn cập nhật an toàn.")
            for resource_ref, value in resource_writes:
                txn.set(resource_ref, value)
            txn.set(dish_ref, dish)
            txn.set(index_ref, index)
            txn.set(versions_ref, versions)
            txn.set(sequence, {"next_id": version_id + 1})
            return {"maMon": dish_id, "maPhienBan": version_id, "message": "Đã cập nhật món riêng và lưu phiên bản công thức mới."}

        return save(self.client.transaction())

    def hide(self, account_id: int, dish_id: int):
        dish_ref = self.client.collection("dishes").document(str(dish_id))
        index_ref = self.client.collection("catalog_dish_index").document("current")
        favorite_ref = self.client.collection("legacy_MonYeuThich").document(
            legacy_document_id(account_id, dish_id)
        )

        @firestore.transactional
        def save(transaction):
            dish_snapshot = transaction_snapshot(transaction, dish_ref)
            if not dish_snapshot.exists:
                self._not_found()
            dish = dish_snapshot.to_dict()
            source_id = dish.get("maDeXuatNguon")
            if dish.get("trangThai") != "RIENG_TU" or type(source_id) is not int:
                self._not_found()

            proposal_ref = self.client.collection("legacy_DeXuatMon").document(
                legacy_document_id(source_id)
            )
            proposal_snapshot = transaction_snapshot(transaction, proposal_ref)
            if (
                not proposal_snapshot.exists
                or proposal_snapshot.to_dict().get("maNguoiGui") != account_id
            ):
                self._not_found()

            index_snapshot = transaction_snapshot(transaction, index_ref)
            if not index_snapshot.exists:
                raise AuthError(
                    503, "CATALOG_UNAVAILABLE", "Chưa thể cập nhật kho món. Vui lòng thử lại."
                )
            index = index_snapshot.to_dict()
            items = list(index.get("items", []))
            matching = [row for row in items if row.get("maMon") == dish_id]
            if len(matching) != 1 or matching[0].get("trangThai") != "RIENG_TU":
                raise AuthError(
                    503, "CATALOG_UNAVAILABLE", "Chỉ mục món riêng không nhất quán."
                )

            favorite_snapshot = transaction_snapshot(transaction, favorite_ref)
            dish["trangThai"] = "NGUNG_PHUC_VU"
            matching[0]["trangThai"] = "NGUNG_PHUC_VU"
            transaction.set(dish_ref, dish)
            transaction.set(index_ref, index)
            if favorite_snapshot.exists:
                transaction.delete(favorite_ref)
            return {
                "maMon": dish_id,
                "trangThai": "NGUNG_PHUC_VU",
                "message": "Đã ẩn món riêng khỏi kho món ăn và gợi ý thực đơn.",
            }

        return save(self.client.transaction())

    def resubmit(self, account_id, dish_id):
        dish_ref = self.client.collection("dishes").document(str(dish_id))
        index_ref = self.client.collection("catalog_dish_index").document("current")
        proposals = self.client.collection("legacy_DeXuatMon")
        sequence = self.client.collection("migration_meta").document("proposal_sequence")
        initial = 1
        if not sequence.get().exists:
            initial = max((row.to_dict()["maDeXuat"] for row in proposals.stream()), default=0) + 1

        @firestore.transactional
        def save(txn):
            dish = transaction_snapshot(txn, dish_ref).to_dict()
            if not dish or dish.get("trangThai") != "RIENG_TU" or not dish.get("maDeXuatNguon"):
                self._not_found()
            source = transaction_snapshot(txn, proposals.document(legacy_document_id(dish["maDeXuatNguon"]))).to_dict()
            if not source or source.get("maNguoiGui") != account_id:
                self._not_found()
            if source["trangThaiDuyet"] == "CHO_DUYET":
                raise AuthError(409, "PROPOSAL_ALREADY_PENDING", "Món này đang có đề xuất chờ duyệt công khai.")
            if source["trangThaiDuyet"] == "DA_DUYET":
                raise AuthError(409, "DISH_ALREADY_PUBLIC", "Món này đã được duyệt công khai.")
            active = [row for row in dish["phienBan"] if row.get("trangThaiPhienBan") == "HIEU_LUC"]
            if len(active) != 1:
                raise AuthError(409, "CATALOG_VERSION_MISSING", "Món thiếu công thức hiện hành để gửi duyệt.")
            version = active[0]
            catalog_ref = self.client.collection("catalog_detail_index").document("current")
            catalog = transaction_snapshot(txn, catalog_ref).to_dict() or {}
            tools = transaction_snapshot(txn, self.client.collection("catalog_profile_index").document("tools")).to_dict() or {}
            index = transaction_snapshot(txn, index_ref).to_dict()
            counter = transaction_snapshot(txn, sequence)
            ingredients = {row["maNguyenLieu"]: row for row in catalog.get("ingredients", [])}
            units = {row["maDonVi"]: row["kyHieu"] for row in catalog.get("units", [])}
            tool_catalog = {row["maDungCu"]: row for row in catalog.get("tools", []) + tools.get("items", [])}
            if not all(version.get(key) for key in ("nguyenLieu", "dungCu", "buaPhuHop")):
                raise AuthError(409, "CATALOG_RECIPE_INCOMPLETE", "Công thức hiện hành thiếu dữ liệu.")
            def permitted(row):
                return row.get("trangThai") == "DANG_SU_DUNG" or (row.get("trangThai") == "RIENG_TU" and row.get("maDeXuatNguon") == dish["maDeXuatNguon"])

            if any(not permitted(ingredients.get(row["maNguyenLieu"], {})) for row in version["nguyenLieu"]) or any(not permitted(tool_catalog.get(row["maDungCu"], {})) for row in version["dungCu"]):
                raise AuthError(409, "CATALOG_RECIPE_INCOMPLETE", "Công thức có nguyên liệu hoặc dụng cụ riêng cần chuẩn hóa trước khi gửi duyệt.")
            identity = max(initial, counter.to_dict().get("next_id", 1) if counter.exists else 1)
            proposal_ref = proposals.document(legacy_document_id(identity))
            if transaction_snapshot(txn, proposal_ref).exists:
                raise AuthError(409, "PROPOSAL_SEQUENCE_CONFLICT", "Vui lòng gửi lại đề xuất.")
            lines = [row | {"soDong": i, "tenNguyenLieuDeXuat": ingredients[row["maNguyenLieu"]]["tenNguyenLieu"], "donViDeXuat": units[row["maDonVi"]], "giaUocTinh": ingredients[row["maNguyenLieu"]].get("giaThamChieu") if ingredients[row["maNguyenLieu"]]["trangThai"] == "RIENG_TU" else None} for i, row in enumerate(version["nguyenLieu"], 1)]
            from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
            proposal = {"maDeXuat": identity, "maNguoiGui": account_id, "maNguoiDuyet": None, "trangThaiDuyet": "CHO_DUYET", "lyDoTuChoi": None, "maPhienBanSauDuyet": None,
                        "tenMon": version["tenMon"], "loaiMon": version["loaiMon"], "loaiChayMan": version["loaiChayMan"], "duongDanAnh": version.get("duongDanAnh"),
                        **NoiDungCongThuc.cac_truong(version), "ingredients": lines, "tools": [row["maDungCu"] for row in version["dungCu"] if tool_catalog[row["maDungCu"]]["trangThai"] != "RIENG_TU"], "dungCuMoi": [row["tenDungCuChot"] for row in version["dungCu"] if tool_catalog[row["maDungCu"]]["trangThai"] == "RIENG_TU"], "meals": [row["loaiBua"] for row in version["buaPhuHop"]]}
            from decimal import Decimal
            proposal = {key: str(value) if isinstance(value, Decimal) else value for key, value in proposal.items()}
            old_source = dish["maDeXuatNguon"]
            dish["maDeXuatNguon"] = identity
            for row in catalog.get("ingredients", []):
                if row.get("trangThai") == "RIENG_TU" and row.get("maDeXuatNguon") == old_source:
                    row["maDeXuatNguon"] = identity
                    txn.set(self.client.collection("ingredients").document(row["maNguyenLieu"]), row)
            for row in catalog.get("tools", []):
                if row.get("trangThai") == "RIENG_TU" and row.get("maDeXuatNguon") == old_source:
                    row["maDeXuatNguon"] = identity
                    txn.set(self.client.collection("tools").document(str(row["maDungCu"])), row)
            txn.set(catalog_ref, catalog)
            txn.set(proposal_ref, proposal)
            txn.set(dish_ref, dish)
            txn.set(sequence, {"next_id": identity + 1})
            if index is not None:
                for row in index["items"]:
                    if row["maMon"] == dish_id:
                        row["ownerAccountId"] = account_id
                txn.set(index_ref, index)
            return {"maMon": dish_id, "maDeXuat": identity, "trangThaiDuyet": "CHO_DUYET", "message": "Đã gửi lại đề xuất công khai! Đang chờ Quản trị viên xét duyệt."}

        return save(self.client.transaction())

    @staticmethod
    def _not_found():
        raise AuthError(
            404,
            "PRIVATE_DISH_NOT_FOUND",
            "Không tìm thấy món riêng của bạn hoặc món đã được công khai.",
        )
