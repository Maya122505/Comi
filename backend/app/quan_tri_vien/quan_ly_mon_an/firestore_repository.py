"""Firestore reads for the admin dish catalog."""

import hashlib
import json
import unicodedata
from datetime import timezone
from decimal import Decimal, InvalidOperation

from google.cloud import firestore

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
from backend.app.dung_chung.firebase import legacy_document_id, transaction_snapshot
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError, DichVuXacThuc
from backend.app.sinh_vien.de_xuat_mon.dich_vu import DichVuDeXuatMon
from backend.app.sinh_vien.de_xuat_mon.firestore_repository import FirestoreProposalRepository


class FirestoreAdminDishRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)

    @staticmethod
    def _encode_firestore(value):
        if isinstance(value, Decimal):
            return str(value)
        if isinstance(value, dict):
            return {key: FirestoreAdminDishRepository._encode_firestore(item)
                    for key, item in value.items()}
        if isinstance(value, list):
            return [FirestoreAdminDishRepository._encode_firestore(item) for item in value]
        return value

    @staticmethod
    def _quote_with_indexes(payload, catalog, tools_catalog):
        DichVuDeXuatMon.do_dai_utf16(payload["tenMon"], 200)
        instructions = NoiDungCongThuc.cac_truong(payload)["huongDanCheBien"]
        ingredients = payload["ingredients"]
        tools = payload["dungCu"]
        meals = payload["buaAn"]
        if (
            not instructions
            or not ingredients
            or not tools
            or not meals
            or payload["loaiChayMan"] not in {"CHAY", "MAN"}
            or not set(meals) <= {"SANG", "TRUA", "TOI"}
            or len(set(meals)) != len(meals)
            or len(set(tools)) != len(tools)
        ):
            raise AuthError(
                422, "INVALID_RECIPE", "Vui lòng bổ sung hướng dẫn và kiểm tra bữa ăn, dụng cụ."
            )
        if any(row.get("maNguyenLieu") is None for row in ingredients):
            raise AuthError(
                422,
                "CATALOG_INGREDIENT_REQUIRED",
                "Vui lòng chọn nguyên liệu đang sử dụng trong danh mục.",
            )

        active_tools = {
            row["maDungCu"]
            for row in tools_catalog.get("items", [])
            if row.get("trangThai") == "DANG_SU_DUNG"
        }
        if not set(tools) <= active_tools:
            raise AuthError(422, "INVALID_TOOLS", "Vui lòng chọn dụng cụ đang sử dụng.")

        try:
            quote = FirestoreProposalRepository._quote_with_catalog(
                ingredients, 1, catalog
            )
        except AuthError as error:
            if error.code == "DUPLICATE_INGREDIENT":
                raise
            for position, line in enumerate(ingredients, 1):
                try:
                    FirestoreProposalRepository._quote_with_catalog(
                        [line], 1, catalog
                    )
                except AuthError as line_error:
                    ingredient = next(
                        (
                            row for row in catalog.get("ingredients", [])
                            if row["maNguyenLieu"] == line["maNguyenLieu"]
                        ),
                        None,
                    )
                    label = f" ({ingredient['tenNguyenLieu']})" if ingredient else ""
                    raise AuthError(
                        422,
                        line_error.code,
                        f"Dòng nguyên liệu {position}{label}: {line_error.message}",
                    ) from None
            raise
        if not quote["complete"]:
            for position, line in enumerate(ingredients, 1):
                line_quote = FirestoreProposalRepository._quote_with_catalog(
                    [line], 1, catalog
                )
                if not line_quote["complete"]:
                    ingredient = next(
                        row
                        for row in catalog["ingredients"]
                        if row["maNguyenLieu"] == line["maNguyenLieu"]
                    )
                    raise AuthError(
                        422,
                        "DISH_COST_INCOMPLETE",
                        f"Dòng nguyên liệu {position} ({ingredient['tenNguyenLieu']}): "
                        "Chưa đủ dữ liệu tính chi phí. Vui lòng kiểm tra giá tham chiếu "
                        "và đơn vị quy đổi.",
                    )
            raise AuthError(
                422,
                "DISH_COST_INCOMPLETE",
                "Chưa đủ dữ liệu tính chi phí. Vui lòng kiểm tra giá tham chiếu "
                "và đơn vị quy đổi của nguyên liệu.",
            )
        return {
            "tongDuKien": quote["tongDuKien"],
            "complete": quote["complete"],
            "message": quote["message"],
        }

    def quote(self, payload):
        catalog = self.client.collection("catalog_detail_index").document("current").get()
        tools = self.client.collection("catalog_profile_index").document("tools").get()
        if not catalog.exists or not tools.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục.")
        return self._quote_with_indexes(payload, catalog.to_dict(), tools.to_dict())

    def _current_dish(self, dish_id):
        snapshot = self.client.collection("dishes").document(str(dish_id)).get()
        dish = snapshot.to_dict() if snapshot.exists else None
        if not dish or dish.get("trangThai") not in {"CONG_KHAI", "NGUNG_PHUC_VU"}:
            raise AuthError(
                404, "DISH_NOT_FOUND", "Món ăn không còn tồn tại. Vui lòng tải lại danh sách."
            )
        proposal_id = dish.get("maDeXuatNguon")
        if proposal_id is not None:
            proposal_snapshot = self.client.collection("legacy_DeXuatMon").document(
                legacy_document_id(proposal_id)
            ).get()
            proposal = proposal_snapshot.to_dict() if proposal_snapshot.exists else None
            if not proposal or proposal.get("trangThaiDuyet") != "DA_DUYET":
                raise AuthError(
                    404,
                    "DISH_NOT_FOUND",
                    "Món ăn không còn tồn tại. Vui lòng tải lại danh sách.",
                )
        versions = [
            row for row in dish.get("phienBan", [])
            if row.get("trangThaiPhienBan") == "HIEU_LUC"
        ]
        if not versions:
            raise AuthError(
                409,
                "DISH_VERSION_MISSING",
                "Không tìm thấy phiên bản hiện hành. Vui lòng tải lại danh sách.",
            )
        if len(versions) != 1:
            raise RuntimeError(f"Dish {dish_id} has multiple current versions")
        return dish, versions[0]

    def list(self, query="", state=None):
        key = unicodedata.normalize("NFC", query).casefold().strip()
        items = []
        for snapshot in self.client.collection("dishes").stream():
            dish = snapshot.to_dict()
            if dish.get("trangThai") not in {"CONG_KHAI", "NGUNG_PHUC_VU"}:
                continue
            if state is not None and dish.get("trangThai") != state:
                continue
            proposal_id = dish.get("maDeXuatNguon")
            if proposal_id is not None:
                proposal_snapshot = self.client.collection("legacy_DeXuatMon").document(
                    legacy_document_id(proposal_id)
                ).get()
                proposal = proposal_snapshot.to_dict() if proposal_snapshot.exists else None
                if not proposal or proposal.get("trangThaiDuyet") != "DA_DUYET":
                    continue
            versions = [
                row for row in dish.get("phienBan", [])
                if row.get("trangThaiPhienBan") == "HIEU_LUC"
            ]
            if len(versions) != 1:
                continue
            version = versions[0]
            if key and key not in unicodedata.normalize(
                "NFC", version["tenMon"]
            ).casefold():
                continue
            items.append(
                {
                    "maMon": dish["maMon"],
                    "trangThai": dish["trangThai"],
                    "maPhienBan": version["maPhienBan"],
                    "tenMon": version["tenMon"],
                    "loaiChayMan": version.get("loaiChayMan"),
                    "loaiMon": version.get("loaiMon"),
                    "duongDanAnh": version.get("duongDanAnh"),
                }
            )
        items.sort(key=lambda row: row["maMon"])
        return items

    @staticmethod
    def _render_detail(dish_id, dish, version, catalog):
        ingredients = {
            row["maNguyenLieu"]: row for row in catalog.get("ingredients", [])
        }
        units = {row["maDonVi"]: row for row in catalog.get("units", [])}
        recipe_rows = []
        for row in version.get("nguyenLieu", []):
            ingredient = ingredients.get(row["maNguyenLieu"])
            unit = units.get(row["maDonVi"])
            if ingredient is None or unit is None:
                continue
            recipe_rows.append(
                {
                    "maNguyenLieu": row["maNguyenLieu"],
                    "tenNguyenLieu": ingredient["tenNguyenLieu"],
                    "soLuong": str(row["soLuong"]),
                    "maDonVi": row["maDonVi"],
                    "donVi": unit.get("kyHieu"),
                    "duongDanAnh": ingredient.get("duongDanAnh"),
                }
            )
        recipe_rows.sort(key=lambda row: row["maNguyenLieu"])
        tools = sorted(
            version.get("dungCu", []), key=lambda row: row.get("maDungCu", 0)
        )
        meals = sorted(row["loaiBua"] for row in version.get("buaPhuHop", []))
        result = {
            "maMon": dish_id,
            "trangThai": dish["trangThai"],
            "maPhienBan": version["maPhienBan"],
            "tenMon": version["tenMon"],
            **NoiDungCongThuc.cac_truong(version),
            "loaiChayMan": version.get("loaiChayMan"),
            "loaiMon": version.get("loaiMon"),
            "duongDanAnh": version.get("duongDanAnh"),
            "ingredients": recipe_rows,
            "tools": [row.get("tenDungCuChot") for row in tools],
            "dungCu": [row["maDungCu"] for row in tools],
            "buaAn": meals,
        }
        result["token"] = hashlib.sha256(
            json.dumps(result, ensure_ascii=False, sort_keys=True).encode()
        ).hexdigest()
        return result

    def detail(self, dish_id):
        dish, version = self._current_dish(dish_id)
        catalog_snapshot = self.client.collection("catalog_detail_index").document("current").get()
        if not catalog_snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục nguyên liệu.")
        return self._render_detail(dish_id, dish, version, catalog_snapshot.to_dict())

    def export_rows(self):
        rows = []
        for dish in self.list():
            detail = self.detail(dish["maMon"])
            parsed = NoiDungCongThuc.cac_truong(detail)
            tools = ", ".join(sorted(detail["tools"], key=str.casefold))
            meals = ", ".join(detail["buaAn"])
            for ingredient in sorted(
                detail["ingredients"], key=lambda row: row["tenNguyenLieu"].casefold()
            ):
                rows.append([
                    detail["maMon"],
                    detail["tenMon"],
                    detail["loaiMon"] or "",
                    detail["loaiChayMan"] or "",
                    detail["trangThai"],
                    parsed["moTaNgan"] or "",
                    parsed["thoiGianChuanBi"]
                    if parsed["thoiGianChuanBi"] is not None
                    else "",
                    parsed["thoiGianNau"] if parsed["thoiGianNau"] is not None else "",
                    parsed["doKho"] or "",
                    parsed["huongDanCheBien"],
                    parsed["meoNau"] or "",
                    detail["duongDanAnh"] or "",
                    tools,
                    meals,
                    ingredient["tenNguyenLieu"],
                    ingredient["soLuong"],
                    ingredient["donVi"],
                ])
        return rows

    def _next_dish_id(self):
        ids = []
        for snapshot in self.client.collection("dishes").stream():
            identity = snapshot.to_dict().get("maMon")
            if type(identity) is not int or identity <= 0:
                raise RuntimeError("Invalid existing dish ID")
            ids.append(identity)
        return max(ids, default=0) + 1

    def _next_version_id(self):
        ids = []
        for snapshot in self.client.collection("dishes").stream():
            for version in snapshot.to_dict().get("phienBan", []):
                identity = version.get("maPhienBan")
                if type(identity) is not int or identity <= 0:
                    raise RuntimeError("Invalid existing recipe version ID")
                ids.append(identity)
        return max(ids, default=0) + 1

    def save(self, payload, dish_id=None):
        catalog_ref = self.client.collection("catalog_detail_index").document("current")
        tools_ref = self.client.collection("catalog_profile_index").document("tools")
        list_ref = self.client.collection("catalog_dish_index").document("current")
        versions_ref = self.client.collection("catalog_version_index").document("current")
        dish_sequence_ref = self.client.collection("migration_meta").document("dish_sequence")
        version_sequence_ref = self.client.collection("migration_meta").document(
            "version_sequence"
        )
        initial_dish_id = self._next_dish_id() if dish_id is None else None
        initial_version_id = self._next_version_id()
        name = DichVuDeXuatMon.do_dai_utf16(payload["tenMon"], 200)
        recipe = NoiDungCongThuc.cac_truong(payload)
        timestamp = DichVuXacThuc.gio_utc().replace(tzinfo=timezone.utc)

        @firestore.transactional
        def save_transaction(transaction):
            catalog_snapshot = transaction_snapshot(transaction, catalog_ref)
            tools_snapshot = transaction_snapshot(transaction, tools_ref)
            list_snapshot = transaction_snapshot(transaction, list_ref)
            versions_snapshot = transaction_snapshot(transaction, versions_ref)
            dish_sequence = transaction_snapshot(transaction, dish_sequence_ref)
            version_sequence = transaction_snapshot(transaction, version_sequence_ref)
            if not all(
                snapshot.exists
                for snapshot in (
                    catalog_snapshot, tools_snapshot, list_snapshot, versions_snapshot
                )
            ):
                raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục món ăn.")

            catalog = catalog_snapshot.to_dict()
            tools_catalog = tools_snapshot.to_dict()
            dish_index = list_snapshot.to_dict()
            version_index = versions_snapshot.to_dict()
            if not isinstance(dish_index.get("items"), list) or not isinstance(
                version_index.get("versions"), dict
            ):
                raise AuthError(503, "CATALOG_UNAVAILABLE", "Danh mục món ăn chưa sẵn sàng.")

            if dish_sequence.exists:
                next_dish_id = dish_sequence.to_dict().get("next_id")
            else:
                next_dish_id = initial_dish_id
            if version_sequence.exists:
                next_version_id = version_sequence.to_dict().get("next_id")
            else:
                next_version_id = initial_version_id
            if dish_id is None and (
                type(next_dish_id) is not int
                or next_dish_id <= 0
                or next_dish_id < initial_dish_id
            ):
                raise AuthError(
                    503, "FIRESTORE_SEQUENCE_NOT_READY", "Bộ đếm mã món ăn chưa sẵn sàng."
                )
            if (
                type(next_version_id) is not int
                or next_version_id <= 0
                or next_version_id < initial_version_id
            ):
                raise AuthError(
                    503, "FIRESTORE_SEQUENCE_NOT_READY", "Bộ đếm phiên bản món ăn chưa sẵn sàng."
                )

            selected_dish_id = dish_id if dish_id is not None else next_dish_id
            if type(selected_dish_id) is not int or selected_dish_id <= 0:
                raise RuntimeError("Invalid dish ID")
            dish_ref = self.client.collection("dishes").document(str(selected_dish_id))
            dish_snapshot = transaction_snapshot(transaction, dish_ref)
            dish = dish_snapshot.to_dict() if dish_snapshot.exists else None
            old_version = None

            if dish_id is None:
                if dish is not None:
                    raise AuthError(
                        503, "FIRESTORE_SEQUENCE_COLLISION", "Mã món ăn đã tồn tại."
                    )
                dish = {
                    "maMon": selected_dish_id,
                    "trangThai": "CONG_KHAI",
                    "maDeXuatNguon": None,
                    "phienBan": [],
                }
            else:
                if not dish or dish.get("trangThai") not in {"CONG_KHAI", "NGUNG_PHUC_VU"}:
                    raise AuthError(
                        404, "DISH_NOT_FOUND", "Món ăn không còn tồn tại. Vui lòng tải lại danh sách."
                    )
                proposal_id = dish.get("maDeXuatNguon")
                if proposal_id is not None:
                    proposal_ref = self.client.collection("legacy_DeXuatMon").document(
                        legacy_document_id(proposal_id)
                    )
                    proposal_snapshot = transaction_snapshot(transaction, proposal_ref)
                    proposal = proposal_snapshot.to_dict() if proposal_snapshot.exists else None
                    if not proposal or proposal.get("trangThaiDuyet") != "DA_DUYET":
                        raise AuthError(
                            404,
                            "DISH_NOT_FOUND",
                            "Món ăn không còn tồn tại. Vui lòng tải lại danh sách.",
                        )
                active_versions = [
                    row for row in dish.get("phienBan", [])
                    if row.get("trangThaiPhienBan") == "HIEU_LUC"
                ]
                if len(active_versions) != 1:
                    raise AuthError(
                        409,
                        "DISH_VERSION_MISSING",
                        "Không tìm thấy phiên bản hiện hành. Vui lòng tải lại danh sách.",
                    )
                old_version = active_versions[0]
                current = self._render_detail(dish_id, dish, old_version, catalog)
                if payload.get("expectedToken") != current["token"]:
                    raise AuthError(
                        409, "DISH_CHANGED", "Món ăn đã thay đổi. Vui lòng tải lại danh sách."
                    )

            quote = self._quote_with_indexes(payload, catalog, tools_catalog)
            if not quote["complete"]:
                raise AuthError(
                    422,
                    "DISH_COST_INCOMPLETE",
                    "Chưa đủ dữ liệu tính chi phí. Vui lòng kiểm tra giá tham chiếu "
                    "và đơn vị quy đổi của nguyên liệu.",
                )
            used_versions = version_index["versions"]
            if str(next_version_id) in used_versions:
                raise AuthError(
                    503, "FIRESTORE_SEQUENCE_COLLISION", "Mã phiên bản món ăn đã tồn tại."
                )
            tool_catalog = {
                row["maDungCu"]: row
                for row in tools_catalog.get("items", [])
                if row.get("trangThai") == "DANG_SU_DUNG"
            }
            version = self._encode_firestore({
                **recipe,
                "maPhienBan": next_version_id,
                "maMon": selected_dish_id,
                "tenMon": name,
                "loaiChayMan": payload["loaiChayMan"],
                "loaiMon": payload.get(
                    "loaiMon", old_version.get("loaiMon") if old_version else None
                ),
                "duongDanAnh": payload.get(
                    "duongDanAnh", old_version.get("duongDanAnh") if old_version else None
                ),
                "ngayTao": timestamp,
                "trangThaiPhienBan": "HIEU_LUC",
                "nguyenLieu": [
                    {
                        "maNguyenLieu": row["maNguyenLieu"],
                        "maDonVi": row["maDonVi"],
                        "soLuong": format(Decimal(row["soLuong"]), ".3f"),
                    }
                    for row in payload["ingredients"]
                ],
                "dungCu": [
                    {
                        "maDungCu": identity,
                        "tenDungCuChot": tool_catalog[identity]["tenDungCu"],
                    }
                    for identity in payload["dungCu"]
                ],
                "buaPhuHop": [{"loaiBua": meal} for meal in payload["buaAn"]],
            })
            if old_version is not None:
                for version_row in dish["phienBan"]:
                    if version_row["maPhienBan"] == old_version["maPhienBan"]:
                        version_row["trangThaiPhienBan"] = "HET_HIEU_LUC"
                        break
            dish["phienBan"].append(version)

            version_index["versions"][str(next_version_id)] = version
            dish_index["items"] = [
                row for row in dish_index["items"] if row.get("maMon") != selected_dish_id
            ]
            if dish["trangThai"] == "CONG_KHAI":
                dish_index["items"].append({
                    key: dish.get(key) if key in {"maMon", "trangThai"} else version.get(key)
                    for key in (
                        "maMon", "maPhienBan", "tenMon", "loaiChayMan", "trangThai", "loaiMon",
                        "duongDanAnh", "calo", "mucTieuDinhDuong",
                    )
                })
                dish_index["items"].sort(key=lambda row: row["maMon"])

            if max(
                len(json.dumps(value, default=str, ensure_ascii=False).encode("utf-8"))
                for value in (dish, dish_index, version_index)
            ) > 900_000:
                raise AuthError(413, "DISH_TOO_LARGE", "Dữ liệu món ăn vượt giới hạn lưu trữ.")

            transaction.set(dish_ref, dish)
            transaction.set(list_ref, dish_index)
            transaction.set(versions_ref, version_index)
            transaction.set(version_sequence_ref, {"next_id": next_version_id + 1})
            if dish_id is None:
                transaction.set(dish_sequence_ref, {"next_id": next_dish_id + 1})
            return selected_dish_id, dish, version, quote

        selected_id, dish, version, quote = save_transaction(self.client.transaction())
        result = self._render_detail(
            selected_id,
            dish,
            version,
            self.client.collection("catalog_detail_index").document("current").get().to_dict(),
        )
        return result | {
            "quote": quote,
            "message": "Cập nhật thông tin món ăn thành công"
            if dish_id is not None
            else "Thêm món ăn thành công!",
        }

    def bulk_import(self, rows):
        from backend.app.quan_tri_vien.quan_ly_mon_an.dich_vu import DichVuMonAn

        groups = {}
        for number, row in enumerate(rows, 1):
            key = row.get("maMon")
            if key is None:
                name = (row.get("tenMon") or "").strip()
                if not name:
                    raise AuthError(422, "INVALID_RECIPE", f"Dòng {number}: thiếu tên món mới.")
                key = name.casefold()
            groups.setdefault(key, []).append((number, row))
        collection = self.client.collection("dishes")
        catalog_ref = self.client.collection("catalog_detail_index").document("current")
        tools_ref = self.client.collection("catalog_profile_index").document("tools")
        index_ref = self.client.collection("catalog_dish_index").document("current")
        versions_ref = self.client.collection("catalog_version_index").document("current")
        dish_seq = self.client.collection("migration_meta").document("dish_sequence")
        version_seq = self.client.collection("migration_meta").document("version_sequence")
        aliases = {"sang": "SANG", "sáng": "SANG", "bữa sáng": "SANG", "trua": "TRUA", "trưa": "TRUA", "bữa trưa": "TRUA", "toi": "TOI", "tối": "TOI", "bữa tối": "TOI"}

        @firestore.transactional
        def save(txn):
            catalog = transaction_snapshot(txn, catalog_ref).to_dict()
            tools_catalog = transaction_snapshot(txn, tools_ref).to_dict()
            index = transaction_snapshot(txn, index_ref).to_dict()
            versions = transaction_snapshot(txn, versions_ref).to_dict()
            dish_counter = transaction_snapshot(txn, dish_seq).to_dict() or {}
            version_counter = transaction_snapshot(txn, version_seq).to_dict() or {}
            if not all(value is not None for value in (catalog, tools_catalog, index, versions)):
                raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể cập nhật danh mục món ăn.")
            dishes = {row.to_dict()["maMon"]: row.to_dict() for row in collection.stream(transaction=txn)}
            next_dish = max(dish_counter.get("next_id", 1), max(dishes, default=0) + 1)
            next_version = max(version_counter.get("next_id", 1), max((int(key) for key in versions["versions"]), default=0) + 1)
            ingredient_names = {row["tenNguyenLieu"].strip().casefold(): row["maNguyenLieu"] for row in catalog["ingredients"] if row.get("trangThai") == "DANG_SU_DUNG"}
            unit_names = {row[field].strip().casefold(): row["maDonVi"] for row in catalog["units"] for field in ("kyHieu", "tenDonVi") if row.get(field)}
            tool_names = {row["tenDungCu"].strip().casefold(): row for row in tools_catalog["items"] if row.get("trangThai") == "DANG_SU_DUNG"}
            tool_ids = {row["maDungCu"]: row["tenDungCu"] for row in tool_names.values()}
            current = {key: next((version for version in row.get("phienBan", []) if version.get("trangThaiPhienBan") == "HIEU_LUC"), None) for key, row in dishes.items()}
            existing_names = {row["tenMon"].strip().casefold() for key, row in current.items() if row and dishes[key]["trangThai"] in {"CONG_KHAI", "NGUNG_PHUC_VU"}}
            writes = {}
            created = updated = skipped = 0
            for key, entries in groups.items():
                is_new = isinstance(key, str)
                first_number, first = entries[0]
                def pick(field):
                    return next((str(row[field]).strip() for _, row in entries if row.get(field) is not None and str(row[field]).strip()), None) if is_new else first.get(field)
                old = None if is_new else current.get(key)
                if not is_new and old is None:
                    skipped += len(entries)
                    continue
                if not is_new and dishes[key]["trangThai"] not in {"CONG_KHAI", "NGUNG_PHUC_VU"}:
                    raise AuthError(404, "DISH_NOT_FOUND", "Món ăn không thuộc danh mục quản trị.")
                if is_new and key in existing_names:
                    raise AuthError(409, "DISH_EXISTS", f"Dòng {first_number}: Món đã tồn tại.")
                payload = dict(old or {})
                for field in ("tenMon", "loaiMon", "loaiChayMan", "moTaNgan", "doKho", "huongDanCheBien", "meoNau", "duongDanAnh"):
                    value = pick(field)
                    if value:
                        payload[field] = str(value).replace("_x000D_", "").replace("\r\n", "\n").replace("\r", "\n").strip()
                for field in ("thoiGianChuanBi", "thoiGianNau"):
                    value = pick(field)
                    if value:
                        payload[field] = DichVuMonAn._doc_so_nguyen_tuy_chon(value, first_number, field)
                payload["dungCu"] = [row["maDungCu"] for row in (old or {}).get("dungCu", [])]
                payload["buaAn"] = [row["loaiBua"] for row in (old or {}).get("buaPhuHop", [])] or ["TRUA", "TOI"]
                if pick("dungCu"):
                    try:
                        payload["dungCu"] = list(dict.fromkeys(tool_names[value.strip().casefold()]["maDungCu"] for value in pick("dungCu").split(",") if value.strip()))
                    except KeyError:
                        raise AuthError(422, "INVALID_TOOLS", f"Dòng {first_number}: Dụng cụ chưa có trong danh mục.") from None
                if pick("buaPhuHop"):
                    payload["buaAn"] = list(dict.fromkeys(aliases.get(value.strip().casefold(), value.strip().upper()) for value in pick("buaPhuHop").split(",") if value.strip()))
                payload["ingredients"] = list((old or {}).get("nguyenLieu", []))
                if any(any(row.get(field) for field in ("tenNguyenLieu", "soLuong", "donVi")) for _, row in entries):
                    payload["ingredients"] = []
                    for number, row in entries:
                        name, qty, unit = [(row.get(field) or "").strip() for field in ("tenNguyenLieu", "soLuong", "donVi")]
                        if not any((name, qty, unit)):
                            continue
                        if not all((name, qty, unit)):
                            raise AuthError(422, "INVALID_RECIPE", f"Dòng {number}: Thiếu thông tin nguyên liệu.")
                        try:
                            amount = Decimal(qty.replace(",", "."))
                            ingredient_id = ingredient_names[name.casefold()]
                            unit_id = unit_names[unit.casefold()]
                        except (KeyError, InvalidOperation):
                            raise AuthError(422, "INVALID_RECIPE", f"Dòng {number}: Nguyên liệu, đơn vị hoặc định lượng không hợp lệ.") from None
                        if not amount.is_finite() or amount <= 0:
                            raise AuthError(422, "INVALID_QUANTITY", f"Dòng {number}: Số lượng phải lớn hơn 0.")
                        payload["ingredients"].append({"maNguyenLieu": ingredient_id, "maDonVi": unit_id, "soLuong": amount})
                if not payload.get("tenMon") or not payload.get("loaiMon") or not payload.get("loaiChayMan"):
                    raise AuthError(422, "INVALID_RECIPE", f"Dòng {first_number}: Thiếu thông tin món.")
                quote = self._quote_with_indexes(payload, catalog, tools_catalog)
                if not quote["complete"]:
                    raise AuthError(422, "DISH_COST_INCOMPLETE", f"Dòng {first_number}: Chưa đủ dữ liệu tính chi phí.")
                identity = next_dish if is_new else key
                dish = {"maMon": identity, "trangThai": "CONG_KHAI", "maDeXuatNguon": None, "phienBan": []} if is_new else dishes[key]
                state = pick("trangThai") or dish["trangThai"]
                recipe = self._encode_firestore(NoiDungCongThuc.cac_truong(payload))
                version = {**recipe, "maPhienBan": next_version, "maMon": identity, "tenMon": payload["tenMon"], "loaiMon": payload["loaiMon"], "loaiChayMan": payload["loaiChayMan"], "duongDanAnh": payload.get("duongDanAnh"), "trangThaiPhienBan": "HIEU_LUC", "ngayTao": DichVuXacThuc.gio_utc().replace(tzinfo=timezone.utc),
                           "nguyenLieu": [{"maNguyenLieu": line["maNguyenLieu"], "maDonVi": line["maDonVi"], "soLuong": format(Decimal(line["soLuong"]), ".3f")} for line in payload["ingredients"]], "dungCu": [{"maDungCu": tool, "tenDungCuChot": tool_ids[tool]} for tool in payload["dungCu"]], "buaPhuHop": [{"loaiBua": meal} for meal in payload["buaAn"]]}
                compare_fields = set(version) - {"maPhienBan", "ngayTao", "trangThaiPhienBan"}
                changed = is_new or any(old.get(field) != version[field] for field in compare_fields)
                if not changed and state == dish["trangThai"]:
                    skipped += 1
                    continue
                if changed:
                    dish["phienBan"] = [row | {"trangThaiPhienBan": "HET_HIEU_LUC"} if row.get("trangThaiPhienBan") == "HIEU_LUC" else row for row in dish["phienBan"]] + [version]
                    versions["versions"][str(next_version)] = version
                    next_version += 1
                else:
                    version = old
                dish["trangThai"] = state
                index["items"] = [row for row in index["items"] if row["maMon"] != identity]
                if state == "CONG_KHAI":
                    index["items"].append({field: version.get(field) for field in ("maMon", "maPhienBan", "tenMon", "loaiMon", "loaiChayMan", "duongDanAnh", "calo", "mucTieuDinhDuong")} | {"trangThai": state})
                writes[identity] = dish
                if is_new:
                    created += 1
                    next_dish += 1
                    existing_names.add(key)
                else:
                    updated += 1
            index["items"].sort(key=lambda row: row["maMon"])
            if len(writes) > 495 or any(len(json.dumps(value, default=str, ensure_ascii=False).encode("utf-8")) > 900_000 for value in [index, versions, *writes.values()]):
                raise AuthError(413, "DISH_TOO_LARGE", "File vượt giới hạn lưu trữ một lần cập nhật.")
            for identity, dish in writes.items():
                txn.set(collection.document(str(identity)), dish)
            txn.set(index_ref, index)
            txn.set(versions_ref, versions)
            txn.set(dish_seq, {"next_id": next_dish})
            txn.set(version_seq, {"next_id": next_version})
            return {"updated": updated, "created": created, "skipped": skipped, "message": f"Đã thêm {created} món mới, cập nhật {updated} món ăn (bỏ qua {skipped} dòng)."}

        return save(self.client.transaction())

    def change_state(self, dish_id, expected_token, activate):
        catalog_ref = self.client.collection("catalog_detail_index").document("current")
        tools_ref = self.client.collection("catalog_profile_index").document("tools")
        list_ref = self.client.collection("catalog_dish_index").document("current")
        dish_ref = self.client.collection("dishes").document(str(dish_id))
        expected_state = "NGUNG_PHUC_VU" if activate else "CONG_KHAI"

        @firestore.transactional
        def change(transaction):
            dish_snapshot = transaction_snapshot(transaction, dish_ref)
            catalog_snapshot = transaction_snapshot(transaction, catalog_ref)
            tools_snapshot = transaction_snapshot(transaction, tools_ref)
            list_snapshot = transaction_snapshot(transaction, list_ref)
            dish = dish_snapshot.to_dict() if dish_snapshot.exists else None
            if not dish or dish.get("trangThai") not in {"CONG_KHAI", "NGUNG_PHUC_VU"}:
                raise AuthError(
                    404, "DISH_NOT_FOUND", "Món ăn không còn tồn tại. Vui lòng tải lại danh sách."
                )
            if not all(snapshot.exists for snapshot in (catalog_snapshot, tools_snapshot, list_snapshot)):
                raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục món ăn.")
            if dish.get("maDeXuatNguon") is not None:
                proposal_ref = self.client.collection("legacy_DeXuatMon").document(
                    legacy_document_id(dish["maDeXuatNguon"])
                )
                proposal_snapshot = transaction_snapshot(transaction, proposal_ref)
                proposal = proposal_snapshot.to_dict() if proposal_snapshot.exists else None
                if not proposal or proposal.get("trangThaiDuyet") != "DA_DUYET":
                    raise AuthError(
                        404,
                        "DISH_NOT_FOUND",
                        "Món ăn không còn tồn tại. Vui lòng tải lại danh sách.",
                    )

            active_versions = [
                row for row in dish.get("phienBan", [])
                if row.get("trangThaiPhienBan") == "HIEU_LUC"
            ]
            if len(active_versions) != 1:
                raise AuthError(
                    409,
                    "DISH_VERSION_MISSING",
                    "Không tìm thấy phiên bản hiện hành. Vui lòng tải lại danh sách.",
                )
            version = active_versions[0]
            catalog = catalog_snapshot.to_dict()
            result = self._render_detail(dish_id, dish, version, catalog)
            if result["token"] != expected_token or dish["trangThai"] != expected_state:
                raise AuthError(
                    409,
                    "DISH_CHANGED",
                    "Trạng thái món ăn đã thay đổi. Vui lòng tải lại danh sách.",
                )

            quote = None
            if activate:
                quote = self._quote_with_indexes(
                    {
                        "tenMon": version["tenMon"],
                        "huongDanCheBien": version["huongDanCheBien"],
                        "ingredients": version.get("nguyenLieu", []),
                        "dungCu": [row["maDungCu"] for row in version.get("dungCu", [])],
                        "buaAn": [row["loaiBua"] for row in version.get("buaPhuHop", [])],
                        "loaiChayMan": version.get("loaiChayMan"),
                    },
                    catalog,
                    tools_snapshot.to_dict(),
                )
                if not quote["complete"]:
                    raise AuthError(
                        422,
                        "DISH_COST_INCOMPLETE",
                        "Chưa đủ dữ liệu tính chi phí. Vui lòng kiểm tra giá tham chiếu "
                        "và đơn vị quy đổi của nguyên liệu.",
                    )
            dish["trangThai"] = "CONG_KHAI" if activate else "NGUNG_PHUC_VU"
            index = list_snapshot.to_dict()
            if not isinstance(index.get("items"), list):
                raise AuthError(503, "CATALOG_UNAVAILABLE", "Danh mục món ăn chưa sẵn sàng.")
            index["items"] = [
                row for row in index.get("items", []) if row.get("maMon") != dish_id
            ]
            if activate:
                index["items"].append({
                    key: dish.get(key) if key in {"maMon", "trangThai"} else version.get(key)
                    for key in (
                        "maMon", "maPhienBan", "tenMon", "loaiChayMan", "trangThai", "loaiMon",
                        "duongDanAnh", "calo", "mucTieuDinhDuong",
                    )
                })
                index["items"].sort(key=lambda row: row["maMon"])
            if len(json.dumps(index, default=str, ensure_ascii=False).encode("utf-8")) > 900_000:
                raise AuthError(413, "DISH_INDEX_TOO_LARGE", "Danh mục món ăn vượt giới hạn lưu trữ.")
            transaction.set(dish_ref, dish)
            transaction.set(list_ref, index)
            return dish, version, catalog, quote

        dish, version, catalog, quote = change(self.client.transaction())
        result = self._render_detail(dish_id, dish, version, catalog)
        return result | {
            "quote": quote,
            "message": "Đã kích hoạt lại món ăn" if activate else "Đã ngừng phục vụ món ăn",
        }

    def create_tool(self, name):
        name = name.strip()
        if not name or len(name.encode("utf-16-le")) // 2 > 200:
            raise AuthError(
                422, "INVALID_TOOL_NAME", "Vui lòng nhập tên dụng cụ từ 1 đến 200 ký tự."
            )
        index_ref = self.client.collection("catalog_profile_index").document("tools")
        sequence_ref = self.client.collection("migration_meta").document("tool_sequence")
        index_snapshot = index_ref.get()
        if not index_snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục dụng cụ.")
        existing_ids = [
            row.get("maDungCu") for row in index_snapshot.to_dict().get("items", [])
        ]
        existing_ids.extend(
            snapshot.to_dict().get("maDungCu")
            for snapshot in self.client.collection("tools").stream()
        )
        if any(type(identity) is not int or identity <= 0 for identity in existing_ids):
            raise RuntimeError("Invalid existing tool ID")
        initial_id = max(existing_ids, default=0) + 1

        @firestore.transactional
        def create(transaction):
            index = transaction_snapshot(transaction, index_ref)
            sequence = transaction_snapshot(transaction, sequence_ref)
            if not index.exists:
                raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục dụng cụ.")
            catalog = index.to_dict()
            items = catalog.get("items")
            if not isinstance(items, list):
                raise AuthError(503, "CATALOG_UNAVAILABLE", "Danh mục dụng cụ chưa sẵn sàng.")
            if any(row.get("tenDungCu") == name for row in items):
                raise AuthError(
                    409, "TOOL_EXISTS", "Dụng cụ đã có trong danh mục. Vui lòng chọn dụng cụ hiện có."
                )
            next_id = sequence.to_dict().get("next_id") if sequence.exists else initial_id
            if type(next_id) is not int or next_id < initial_id:
                raise AuthError(
                    503, "FIRESTORE_SEQUENCE_NOT_READY", "Bộ đếm mã dụng cụ chưa sẵn sàng."
                )
            tool_ref = self.client.collection("tools").document(str(next_id))
            if transaction_snapshot(transaction, tool_ref).exists:
                raise AuthError(503, "FIRESTORE_SEQUENCE_COLLISION", "Mã dụng cụ đã tồn tại.")
            row = {"maDungCu": next_id, "tenDungCu": name, "trangThai": "DANG_SU_DUNG"}
            items.append(row)
            items.sort(key=lambda item: item["maDungCu"])
            if len(json.dumps(catalog, ensure_ascii=False).encode("utf-8")) > 900_000:
                raise AuthError(413, "TOOL_INDEX_TOO_LARGE", "Danh mục dụng cụ vượt giới hạn lưu trữ.")
            transaction.set(tool_ref, row)
            transaction.set(index_ref, catalog)
            transaction.set(sequence_ref, {"next_id": next_id + 1})
            return row

        return create(self.client.transaction())
