"""Moderation operations backed by Firestore proposal documents."""
# ruff: noqa: E701, E702, E501
import json
from datetime import datetime, timezone
from decimal import Decimal

from google.cloud import firestore
from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.chon_mon import loai_mon as dish_types
from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
from backend.app.dung_chung.firebase import legacy_document_id, transaction_snapshot
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.sinh_vien.de_xuat_mon.firestore_repository import FirestoreProposalRepository


class FirestoreModerationRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client): super().__init__(client)
    def list(self, state="CHO_DUYET"):
        rows = [x.to_dict() for x in self.client.collection("legacy_DeXuatMon").where(filter=FieldFilter("trangThaiDuyet", "==", state)).stream()]
        rows.sort(key=lambda x: x.get("maDeXuat", 0), reverse=True)
        result = []
        for row in rows:
            account = self.client.collection("accounts").document(str(row.get("maNguoiGui"))).get().to_dict() or {}
            item = {"maDeXuat": row.get("maDeXuat"), "tenMon": row.get("tenMon"), "nguoiGui": account.get("hoTen") or account.get("name") or str(row.get("maNguoiGui")), "loaiChayMan": row.get("loaiChayMan"), "loaiMon": row.get("loaiMon"), "duongDanAnh": row.get("duongDanAnh")}
            if state == "TU_CHOI":
                reviewer = self.client.collection("accounts").document(str(row.get("maNguoiDuyet"))).get().to_dict() if row.get("maNguoiDuyet") else None
                item.update({"nguoiDuyet": (reviewer or {}).get("hoTen") if reviewer else None, "lyDoTuChoi": row.get("lyDoTuChoi")})
            result.append(item)
        return result
    def count(self, state): return {"count": len(self.list(state))}
    def detail(self, identity, allow_rejected=False):
        snapshot = self.client.collection("legacy_DeXuatMon").document(legacy_document_id(identity)).get()
        row = snapshot.to_dict() if snapshot.exists else None
        if row is None:
            raise KeyError("PROPOSAL_NOT_FOUND")
        if row.get("trangThaiDuyet") != "CHO_DUYET" and not (allow_rejected and row.get("trangThaiDuyet") == "TU_CHOI"):
            raise KeyError("PROPOSAL_ALREADY_PROCESSED")
        account = self.client.collection("accounts").document(str(row.get("maNguoiGui"))).get().to_dict() or {}
        ingredients = row.get("ingredients")
        tools = row.get("tools")
        meals = row.get("meals")
        if ingredients is None:
            ingredients = [
                item.to_dict()
                for item in self.client.collection("legacy_DeXuatThanhPhan").where(
                    filter=FieldFilter("maDeXuat", "==", identity)
                ).stream()
            ]
            ingredients.sort(key=lambda item: item.get("soDong", 0))
        if tools is None:
            tools = [
                item.to_dict().get("maDungCu")
                for item in self.client.collection("legacy_DeXuatDungCu").where(
                    filter=FieldFilter("maDeXuat", "==", identity)
                ).stream()
            ]
        if meals is None:
            meals = [
                item.to_dict().get("loaiBua")
                for item in self.client.collection("legacy_DeXuatBua").where(
                    filter=FieldFilter("maDeXuat", "==", identity)
                ).stream()
            ]
        new_tools = row.get("dungCuMoi")
        if new_tools is None:
            new_tools = [
                item.to_dict().get("tenDungCu")
                for item in self.client.collection("legacy_DeXuatDungCuMoi").where(
                    filter=FieldFilter("maDeXuat", "==", identity)
                ).stream()
            ]
        if ingredients and "tenNguyenLieuDeXuat" not in ingredients[0]:
            catalog = self.client.collection("catalog_detail_index").document("current").get()
            if not catalog.exists:
                raise AuthError(
                    503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục nguyên liệu."
                )
            data = catalog.to_dict()
            ingredient_by_id = {item["maNguyenLieu"]: item for item in data["ingredients"]}
            unit_by_id = {item["maDonVi"]: item for item in data["units"]}
            source_lines = []
            for index, item in enumerate(ingredients, 1):
                ingredient_id = item.get("maNguyenLieu")
                ingredient = ingredient_by_id.get(ingredient_id)
                unit = unit_by_id.get(item.get("maDonVi"))
                source_lines.append({
                    "soDong": item.get("soDong", index),
                    "tenNguyenLieuDeXuat": item.get("tenNguyenLieuMoi")
                    or (ingredient or {}).get("tenNguyenLieu", ""),
                    "soLuong": str(item.get("soLuong", "")),
                    "donViDeXuat": item.get("tenDonViDeXuat")
                    or (unit or {}).get("kyHieu", ""),
                    "giaUocTinh": item.get("giaUocTinh"),
                    "duongDanAnh": item.get("duongDanAnh"),
                    "maNguyenLieuGoiY": ingredient_id,
                })
            ingredients = source_lines
        return {
            **row,
            "maDeXuat": str(row.get("maDeXuat", identity)),
            "nguoiGui": account.get("hoTen") or account.get("name"),
            "ingredients": ingredients,
            "tools": tools,
            "dungCuMoi": new_tools,
            "meals": meals,
        }

    def reject(self, admin_id, identity, reason):
        ref = self.client.collection("legacy_DeXuatMon").document(legacy_document_id(identity))
        clean = (reason or "").strip()
        if not clean:
            raise KeyError("REJECTION_REASON_REQUIRED")

        @firestore.transactional
        def save(txn):
            snapshot = ref.get(transaction=txn)
            row = snapshot.to_dict() if snapshot.exists else None
            if row is None:
                raise KeyError("PROPOSAL_NOT_FOUND")
            if row.get("trangThaiDuyet") != "CHO_DUYET":
                raise KeyError("PROPOSAL_ALREADY_PROCESSED")
            txn.update(ref, {"trangThaiDuyet": "TU_CHOI", "maNguoiDuyet": admin_id, "lyDoTuChoi": clean})
            name = row.get("tenMon", "")
            return {
                "maDeXuat": identity,
                "maNguoiGui": row.get("maNguoiGui"),
                "message": "Đã từ chối đề xuất món ăn",
                "notification": f"Đề xuất “{name}” đã bị từ chối. Lý do: {clean}",
            }

        return save(self.client.transaction())

    def approve(self, admin_id, identity, approval_payload, *, prepare=None):
        proposal_ref = self.client.collection("legacy_DeXuatMon").document(
            legacy_document_id(identity)
        )
        linked_private = [
            row.to_dict()
            for row in self.client.collection("dishes").where(
                filter=FieldFilter("maDeXuatNguon", "==", identity)
            ).stream()
            if row.to_dict().get("trangThai") == "RIENG_TU"
        ]
        if len(linked_private) > 1:
            raise AuthError(409, "PRIVATE_RECIPE_CHANGED", "Có nhiều món riêng liên kết cùng đề xuất.")
        linked_id = linked_private[0]["maMon"] if linked_private else None

        dish_sequence_ref = self.client.collection("migration_meta").document("dish_sequence")
        version_sequence_ref = self.client.collection("migration_meta").document(
            "version_sequence"
        )
        initial_dish_id = self._next_dish_id() if not dish_sequence_ref.get().exists else None
        initial_version_id = (
            self._next_version_id() if not version_sequence_ref.get().exists else None
        )
        list_ref = self.client.collection("catalog_dish_index").document("current")
        versions_ref = self.client.collection("catalog_version_index").document("current")
        catalog_ref = self.client.collection("catalog_detail_index").document("current")
        tools_ref = self.client.collection("catalog_profile_index").document("tools")

        @firestore.transactional
        def save(transaction):
            proposal_snapshot = transaction_snapshot(transaction, proposal_ref)
            catalog_snapshot = transaction_snapshot(transaction, catalog_ref)
            tools_snapshot = transaction_snapshot(transaction, tools_ref)
            list_snapshot = transaction_snapshot(transaction, list_ref)
            versions_snapshot = transaction_snapshot(transaction, versions_ref)
            dish_sequence = transaction_snapshot(transaction, dish_sequence_ref)
            version_sequence = transaction_snapshot(transaction, version_sequence_ref)
            if not proposal_snapshot.exists:
                raise AuthError(404, "PROPOSAL_NOT_FOUND", "Không tìm thấy đề xuất.")
            proposal = proposal_snapshot.to_dict()
            if proposal.get("trangThaiDuyet") != "CHO_DUYET":
                raise AuthError(409, "PROPOSAL_ALREADY_PROCESSED", "Đề xuất đã được xử lý.")
            if not all(
                snapshot.exists
                for snapshot in (catalog_snapshot, tools_snapshot, list_snapshot, versions_snapshot)
            ):
                raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục duyệt món.")

            catalog_data = catalog_snapshot.to_dict()
            extra_writes = []
            payload = approval_payload
            if prepare is not None:
                payload, extra_writes = prepare(transaction, catalog_data, tools_snapshot.to_dict())
            ingredients = payload["ingredients"]
            source_lines = proposal.get("ingredients")
            if source_lines is None:
                source_query = self.client.collection("legacy_DeXuatThanhPhan").where(
                    filter=FieldFilter("maDeXuat", "==", identity)
                )
                source_lines = [snapshot.to_dict() for snapshot in transaction.get(source_query)]
            source_ids = {
                row.get("soDong", index + 1) for index, row in enumerate(source_lines)
            }
            mapping = payload["mapping"]
            targets = {row.get("maNguyenLieu") for row in ingredients}
            if (
                not source_lines
                or any(row.get("maNguyenLieu") is None for row in ingredients)
                or len(mapping) != len(source_lines)
                or {row["soDong"] for row in mapping} != source_ids
                or {row["maNguyenLieu"] for row in mapping} != targets
            ):
                raise AuthError(
                    422,
                    "INVALID_SOURCE_MAPPING",
                    "Mọi dòng nguồn phải được liên kết đúng một lần với thành phần đã chuẩn hóa.",
                )

            requested_tools = payload["dungCu"]
            source_new_tools = proposal.get("dungCuMoi")
            if source_new_tools is None:
                tool_query = self.client.collection("legacy_DeXuatDungCuMoi").where(
                    filter=FieldFilter("maDeXuat", "==", identity)
                )
                source_new_tools = [
                    snapshot.to_dict()["tenDungCu"] for snapshot in transaction.get(tool_query)
                ]
            tool_mapping = payload.get("toolMapping", {})
            if (
                set(tool_mapping) != set(source_new_tools)
                or not set(tool_mapping.values()) <= set(requested_tools)
            ):
                raise AuthError(
                    422, "INVALID_TOOL_MAPPING", "Vui lòng liên kết tất cả dụng cụ mới."
                )
            tool_catalog = {
                row["maDungCu"]: row
                for row in tools_snapshot.to_dict().get("items", [])
                if row.get("trangThai") == "DANG_SU_DUNG"
            }
            if (
                not requested_tools
                or len(set(requested_tools)) != len(requested_tools)
                or not set(requested_tools) <= set(tool_catalog)
            ):
                raise AuthError(422, "INVALID_TOOLS", "Dụng cụ không còn hợp lệ.")
            if (
                not payload["buaAn"]
                or len(set(payload["buaAn"])) != len(payload["buaAn"])
            ):
                raise AuthError(422, "INVALID_APPROVAL", "Vui lòng kiểm tra lựa chọn bữa ăn.")
            name = payload["tenMon"].strip()
            if not name or not NoiDungCongThuc.cac_truong(payload)["huongDanCheBien"]:
                raise AuthError(
                    422, "INVALID_APPROVAL", "Vui lòng bổ sung tên món và hướng dẫn chế biến."
                )
            dish_type = payload.get("loaiMon") or proposal.get("loaiMon")
            if dish_type is not None and dish_type not in dish_types.TYPES:
                raise AuthError(422, "INVALID_DISH_TYPE", "Loại món không hợp lệ.")
            quote = FirestoreProposalRepository._quote_with_catalog(
                ingredients, 1, catalog_data
            )
            if not quote["complete"]:
                raise AuthError(
                    422,
                    "APPROVAL_COST_INCOMPLETE",
                    "Chưa đủ giá hoặc quy đổi hợp lệ để phê duyệt. Vui lòng chuẩn hóa danh mục trước.",
                )

            if dish_sequence.exists:
                dish_id = dish_sequence.to_dict().get("next_id")
            else:
                dish_id = initial_dish_id
            if version_sequence.exists:
                version_id = version_sequence.to_dict().get("next_id")
            else:
                version_id = initial_version_id
            if (
                type(dish_id) is not int or dish_id <= 0
                or type(version_id) is not int or version_id <= 0
            ):
                raise RuntimeError("Invalid Firestore dish/version sequence")
            allocated_dish_id = dish_id
            if linked_id is not None:
                dish_id = linked_id
            dish_ref = self.client.collection("dishes").document(str(dish_id))
            dish_snapshot = transaction_snapshot(transaction, dish_ref)
            if linked_id is None and dish_snapshot.exists:
                raise RuntimeError("Dish sequence collides with an existing ID")
            if linked_id is not None:
                previous_dish = dish_snapshot.to_dict() if dish_snapshot.exists else None
                if not previous_dish or previous_dish.get("trangThai") != "RIENG_TU" or previous_dish.get("maDeXuatNguon") != identity:
                    raise AuthError(409, "PRIVATE_RECIPE_CHANGED", "Món không còn ở trạng thái riêng tư.")
            else:
                previous_dish = None
            if str(version_id) in versions_snapshot.to_dict().get("versions", {}):
                raise RuntimeError("Version sequence collides with an existing ID")

            recipe_content = NoiDungCongThuc.cac_truong(payload)
            version = {
                "maPhienBan": version_id,
                "maMon": dish_id,
                "tenMon": name,
                "loaiChayMan": payload["loaiChayMan"],
                "loaiMon": dish_type,
                "duongDanAnh": payload.get("duongDanAnh", proposal.get("duongDanAnh")),
                **recipe_content,
                "trangThaiPhienBan": "HIEU_LUC",
                "ngayTao": datetime.now(timezone.utc),
                "nguyenLieu": [
                    {
                        "maNguyenLieu": row["maNguyenLieu"],
                        "maDonVi": row["maDonVi"],
                        "soLuong": str(row["soLuong"]),
                    }
                    for row in ingredients
                ],
                "dungCu": [
                    {
                        "maDungCu": tool_id,
                        "tenDungCuChot": tool_catalog[tool_id]["tenDungCu"],
                    }
                    for tool_id in requested_tools
                ],
                "buaPhuHop": [{"loaiBua": meal} for meal in payload["buaAn"]],
            }

            def encode(value):
                if isinstance(value, Decimal):
                    return str(value)
                if isinstance(value, dict):
                    return {key: encode(item) for key, item in value.items()}
                if isinstance(value, list):
                    return [encode(item) for item in value]
                return value

            version = encode(version)
            old_versions = list((previous_dish or {}).get("phienBan", []))
            current = next((row for row in old_versions if row.get("trangThaiPhienBan") == "HIEU_LUC"), None)
            if current:
                def comparable(row):
                    return {key: value for key, value in row.items() if key not in {"maPhienBan", "ngayTao", "trangThaiPhienBan"}}

                if comparable(current) == comparable(version):
                    version = current
                    version_id = current["maPhienBan"]
                else:
                    old_versions = [row | {"trangThaiPhienBan": "HET_HIEU_LUC"} if row.get("trangThaiPhienBan") == "HIEU_LUC" else row for row in old_versions]
                    old_versions.append(version)
            else:
                old_versions.append(version)
            dish = {
                "maMon": dish_id,
                "trangThai": "CONG_KHAI",
                "maDeXuatNguon": identity,
                "phienBan": old_versions,
            }
            dish_index = list_snapshot.to_dict()
            index_items = list(dish_index.get("items", []))
            if linked_id is None and any(row.get("maMon") == dish_id for row in index_items):
                raise RuntimeError("Dish already exists in catalog list index")
            index_items = [row for row in index_items if row.get("maMon") != dish_id]
            index_items.append(
                {
                    "maMon": dish_id,
                    "maPhienBan": version_id,
                    "tenMon": name,
                    "loaiChayMan": payload["loaiChayMan"],
                    "trangThai": "CONG_KHAI",
                    "loaiMon": dish_type,
                    "duongDanAnh": version["duongDanAnh"],
                    "calo": version.get("calo"),
                    "mucTieuDinhDuong": version.get("mucTieuDinhDuong"),
                }
            )
            index_items.sort(key=lambda row: row["maMon"])
            dish_index["items"] = index_items
            version_index = versions_snapshot.to_dict()
            version_rows = dict(version_index.get("versions", {}))
            version_rows[str(version_id)] = version
            version_index["versions"] = version_rows
            if any(
                len(json.dumps(value, ensure_ascii=False, default=str).encode("utf-8")) > 900_000
                for value in (dish, dish_index, version_index)
            ):
                raise AuthError(
                    503, "CATALOG_INDEX_LIMIT", "Danh mục Firestore đã vượt giới hạn cập nhật an toàn."
                )

            for reference, value in extra_writes:
                transaction.set(reference, value)
            transaction.set(dish_ref, dish)
            transaction.set(list_ref, dish_index)
            transaction.set(versions_ref, version_index)
            if linked_id is None:
                transaction.set(dish_sequence_ref, {"next_id": allocated_dish_id + 1})
            transaction.set(
                version_sequence_ref,
                {"next_id": max(version_id + 1, version_sequence.to_dict().get("next_id", 1) if version_sequence.exists else initial_version_id)},
            )
            transaction.update(
                proposal_ref,
                {
                    "trangThaiDuyet": "DA_DUYET",
                    "maNguoiDuyet": admin_id,
                    "lyDoTuChoi": None,
                    "maPhienBanSauDuyet": version_id,
                },
            )
            return {
                "maDeXuat": identity,
                "maMon": dish_id,
                "maPhienBan": version_id,
                "maNguoiGui": proposal.get("maNguoiGui"),
                "message": "Phê duyệt và công khai món ăn thành công",
                "notification": f"Đề xuất “{proposal.get('tenMon', '')}” đã được phê duyệt và công khai.",
            }

        return save(self.client.transaction())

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
