"""Firestore repository for pantry and dish preferences."""
# ruff: noqa: E701, E702, E501

import datetime as dt
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction
from functools import lru_cache

from google.cloud import firestore
from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.firebase import legacy_document_id
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError, DichVuXacThuc


@lru_cache(maxsize=2)
def _recipe_documents(client, dish_ids, index_revision):
    """Reuse immutable recipe versions while both catalog indexes are unchanged."""
    references = [client.collection("dishes").document(str(identity)) for identity in dish_ids]
    return {
        str(version["maPhienBan"]): version
        for snapshot in client.get_all(references)
        if snapshot.exists
        for version in snapshot.to_dict().get("phienBan", [])
    }


def current_recipe_catalog(client):
    """Read current catalog summaries and resolve the compact recipe index."""
    dish_snapshot = client.collection("catalog_dish_index").document("current").get()
    version_snapshot = client.collection("catalog_version_index").document("current").get()
    dishes = dish_snapshot.to_dict()
    versions = version_snapshot.to_dict()
    if dishes is None or versions is None:
        raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục món.")
    version_rows = dict(versions["versions"])
    missing_ids = tuple(
        sorted(
            {
                dish["maMon"]
                for dish in dishes["items"]
                if not (
                    version_rows.get(str(dish["maPhienBan"]), {}).get("nguyenLieu")
                    or version_rows.get(str(dish["maPhienBan"]), {}).get("ingredients")
                )
            }
        )
    )
    if missing_ids:
        revision = (dish_snapshot.update_time, version_snapshot.update_time)
        version_rows.update(_recipe_documents(client, missing_ids, revision))
    return dishes["items"], version_rows


class FirestorePantryRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)

    def _catalog(self):
        snapshot = self.client.collection("catalog_detail_index").document("current").get()
        if not snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục.")
        data = snapshot.to_dict()
        return data, {row["maNguyenLieu"]: row for row in data["ingredients"]}, {
            row["maDonVi"]: row["kyHieu"] for row in data["units"]
        }

    def list(self, account_id):
        data, ingredients, units = self._catalog()
        groups = {row.to_dict()["maNhom"]: row.to_dict()["tenNhom"]
                  for row in self.client.collection("ingredient_groups").stream()}
        rows = [row.to_dict() for row in self.client.collection("legacy_TuLanhSinhVien").where(
            filter=FieldFilter("maTaiKhoan", "==", account_id)
        ).stream()]
        rows.sort(key=lambda row: (row.get("ngayCapNhat") or ""), reverse=True)
        today = dt.datetime.now(dt.timezone.utc).date()
        items = []
        for row in rows:
            ingredient = ingredients.get(row["maNguyenLieu"])
            if ingredient is None:
                continue
            expiry = row.get("hanSuDung")
            state = None
            if expiry:
                days = (dt.date.fromisoformat(str(expiry)) - today).days
                state = "HET_HAN" if days < 0 else "SAP_HET_HAN" if days <= 3 else "CON_HAN"
            items.append({
                "maNguyenLieu": row["maNguyenLieu"], "tenNguyenLieu": ingredient["tenNguyenLieu"],
                "tenNhom": groups.get(ingredient["maNhom"], "Khác"),
                "soLuong": str(row["soLuong"]) if row.get("soLuong") is not None else None,
                "maDonVi": row.get("maDonVi"), "kyHieu": units.get(row.get("maDonVi")),
                "ghiChu": row.get("ghiChu"), "hanSuDung": expiry, "trangThaiHan": state,
                "units": [{"maDonVi": unit["maDonVi"], "kyHieu": units.get(unit["maDonVi"], "")}
                          for unit in ingredient.get("donViQuyDoi", [])],
            })
        return items

    def save(self, account_id, code, quantity, unit, note, expiry):
        _, ingredients, units = self._catalog()
        ingredient = ingredients.get(code)
        if ingredient is None or ingredient["trangThai"] == "NGUNG_SU_DUNG":
            raise AuthError(404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu trong danh mục.")
        if unit is not None and unit not in units:
            raise AuthError(422, "INVALID_UNIT", "Đơn vị không hợp lệ.")
        if unit is None and quantity is not None:
            unit = ingredient["maDonViChuan"]
        self.client.collection("legacy_TuLanhSinhVien").document(
            legacy_document_id(account_id, code)
        ).set({"maTaiKhoan": account_id, "maNguyenLieu": code,
               "soLuong": str(quantity) if quantity is not None else None,
               "maDonVi": unit, "ghiChu": note.strip()[:120] if note else None,
               "hanSuDung": expiry.isoformat() if isinstance(expiry, dt.date) else expiry,
               "ngayCapNhat": DichVuXacThuc.gio_utc().isoformat()})
        return {"items": self.list(account_id), "message": "Đã lưu nguyên liệu vào Tủ lạnh!"}

    def delete(self, account_id, code):
        self.client.collection("legacy_TuLanhSinhVien").document(
            legacy_document_id(account_id, code)
        ).delete()
        return {"items": self.list(account_id), "message": "Đã xóa nguyên liệu khỏi Tủ lạnh."}

    def seed_basics(self, account_id):
        from backend.app.sinh_vien.kho_nguyen_lieu.dich_vu import BASIC_PANTRY_NAMES

        _, ingredients, _ = self._catalog()
        candidates = [row for row in ingredients.values()
                      if row.get("trangThai") == "DANG_SU_DUNG"
                      and " ".join(row["tenNguyenLieu"].lower().split()) in BASIC_PANTRY_NAMES]

        @firestore.transactional
        def add(txn):
            collection = self.client.collection("legacy_TuLanhSinhVien")
            missing = []
            for row in candidates:
                ref = collection.document(legacy_document_id(account_id, row["maNguyenLieu"]))
                if not ref.get(transaction=txn).exists:
                    missing.append((row, ref))
            for row, ref in missing:
                txn.set(ref, {"maTaiKhoan": account_id, "maNguyenLieu": row["maNguyenLieu"],
                              "soLuong": None, "maDonVi": None, "ghiChu": "Gia vị & đồ cơ bản sẵn có",
                              "hanSuDung": None, "ngayCapNhat": DichVuXacThuc.gio_utc().isoformat()})
            return [row["tenNguyenLieu"] for row, _ in missing]

        names = add(self.client.transaction())
        return {"addedCount": len(names), "addedNames": names, "items": self.list(account_id),
                "message": f"Đã đánh dấu sẵn {len(names)} gia vị & gạo cơ bản trong tủ lạnh!" if names
                else "Các gia vị & gạo cơ bản đều đã có sẵn trong tủ lạnh của bạn."}

    def _toggle(self, collection, account_id, dish_id):
        ref = self.client.collection(collection).document(legacy_document_id(account_id, dish_id))
        snapshot = ref.get()
        if snapshot.exists:
            ref.delete()
            active = False
        else:
            ref.set({"maTaiKhoan": account_id, "maMon": dish_id,
                     "ngayTao": DichVuXacThuc.gio_utc().isoformat()})
            active = True
        return active

    def preferences(self, account_id, collection):
        return sorted(row.to_dict()["maMon"] for row in self.client.collection(collection).where(
            filter=FieldFilter("maTaiKhoan", "==", account_id)
        ).stream())

    def toggle_favorite(self, account_id, dish_id):
        active = self._toggle("legacy_MonYeuThich", account_id, dish_id)
        return {"maMon": dish_id, "favorite": active, "favorites": self.preferences(account_id, "legacy_MonYeuThich")}

    def toggle_blocked(self, account_id, dish_id):
        active = self._toggle("legacy_MonKhongThich", account_id, dish_id)
        return {"maMon": dish_id, "blocked": active,
                "blockedDishes": self.preferences(account_id, "legacy_MonKhongThich")}

    def _meal(self, account_id, meal_id):
        for snap in self.client.collection("menus").where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream():
            menu = snap.to_dict()
            for meal in menu.get("buaAn", []):
                if meal.get("maBuaAn") == meal_id:
                    return snap.reference, menu, meal
        raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")

    def meal_pantry_items(self, account_id, meal_id):
        _, _, meal = self._meal(account_id, meal_id)
        if not meal.get("daNau"):
            raise AuthError(409, "MEAL_NOT_COOKED", "Hãy đánh dấu bữa đã nấu trước khi ghi đồ đã hết.")
        stock = {row["maNguyenLieu"]: row for row in self.list(account_id)}
        return [{"maNguyenLieu": row["maNguyenLieu"], "tenNguyenLieu": stock[row["maNguyenLieu"]]["tenNguyenLieu"]}
                for row in meal.get("nguyenLieuKeHoach", []) if row["maNguyenLieu"] in stock]

    def empty_meal_items(self, account_id, meal_id, codes):
        allowed = {row["maNguyenLieu"] for row in self.meal_pantry_items(account_id, meal_id)}
        selected = allowed.intersection(codes)
        for code in selected:
            self.client.collection("legacy_TuLanhSinhVien").document(legacy_document_id(account_id, code)).delete()
        return {"removedCount": len(selected), "message": f"Đã đánh dấu hết {len(selected)} nguyên liệu." if selected else "Không còn nguyên liệu đã chọn trong tủ lạnh."}

    def cook_and_consume(self, account_id, meal_id):
        from backend.app.sinh_vien.kho_nguyen_lieu.dich_vu import DichVuKhoNguyenLieu
        from backend.app.sinh_vien.thuc_don.dich_vu import DichVuThucDon

        meal_ref, _, _ = self._meal(account_id, meal_id)

        @firestore.transactional
        def consume(txn):
            snapshot = meal_ref.get(transaction=txn)
            menu = snapshot.to_dict() if snapshot.exists else None
            meal = next((row for row in (menu or {}).get("buaAn", []) if row["maBuaAn"] == meal_id), None)
            if not menu or menu.get("maTaiKhoan") != account_id or meal is None:
                raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
            DichVuThucDon.kiem_tra_tuan_chua_khoa(meal["ngayAn"])
            if meal.get("daNau"):
                return {"consumedCount": 0, "skipped": [], "message": "Bữa này đã được đánh dấu đã nấu."}
            grouped = defaultdict(list)
            for line in meal.get("nguyenLieuKeHoach", []):
                grouped[line["maNguyenLieu"]].append(line)
            if not grouped:
                raise AuthError(409, "INCOMPLETE_PLAN_SNAPSHOT", "Bữa đã lưu thiếu định lượng nguyên liệu.")
            catalog_snapshot = self.client.collection("catalog_detail_index").document("current").get(transaction=txn)
            if not catalog_snapshot.exists:
                raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục.")
            catalog = catalog_snapshot.to_dict()
            ingredients = {row["maNguyenLieu"]: row for row in catalog["ingredients"]}
            units = {row["maDonVi"]: row["kyHieu"] for row in catalog["units"]}
            stocks = []
            for code in sorted(grouped):
                ref = self.client.collection("legacy_TuLanhSinhVien").document(legacy_document_id(account_id, code))
                stock = ref.get(transaction=txn)
                if stock.exists:
                    stocks.append((code, ref, stock.to_dict()))
            consumed, skipped = 0, []
            for code, ref, item in stocks:
                ingredient = ingredients.get(code, {})
                name = ingredient.get("tenNguyenLieu", code)
                reason = None
                remaining = None
                if item.get("soLuong") is None or item.get("maDonVi") is None:
                    reason = "Chưa có số lượng hoặc đơn vị tồn"
                else:
                    conversions = [(row["maDonVi"], units.get(row["maDonVi"]), Decimal(str(row["heSoQuyDoi"]))) for row in ingredient.get("donViQuyDoi", [])]
                    used = DichVuKhoNguyenLieu.luong_dung_da_chot(grouped[code], item["maDonVi"], units.get(item["maDonVi"]), conversions)
                    if used is None:
                        reason = "Thiếu hệ số quy đổi đáng tin cậy"
                    else:
                        remaining = Fraction(item["soLuong"]) - used
                        if remaining > 0 and (remaining * 1000).denominator != 1:
                            reason = "Số lượng còn lại vượt độ chính xác lưu kho"
                if reason:
                    skipped.append({"name": name, "reason": reason})
                    continue
                if remaining <= 0:
                    txn.delete(ref)
                else:
                    txn.update(ref, {"soLuong": str(Decimal((remaining * 1000).numerator) / 1000), "ngayCapNhat": DichVuXacThuc.gio_utc().isoformat()})
                consumed += 1
            updated = [dict(row) for row in menu["buaAn"]]
            for row in updated:
                if row["maBuaAn"] == meal_id:
                    row["daNau"] = True
            txn.update(meal_ref, {"buaAn": updated})
            message = f"Đã đánh dấu đã nấu và cập nhật {consumed} nguyên liệu trong tủ lạnh."
            if skipped:
                message += " Giữ nguyên: " + "; ".join(f"{x['name']} ({x['reason']})" for x in skipped) + "."
            return {"consumedCount": consumed, "skipped": skipped, "message": message}

        return consume(self.client.transaction())

    def suggestions(self, account_id):
        from backend.app.dung_chung.com_kem.com_kem import ComKem
        from backend.app.sinh_vien.ho_so.firestore_repository import FirestoreProfileRepository

        pantry = self.list(account_id)
        pantry_codes = {row["maNguyenLieu"] for row in pantry}
        expiring = {
            row["maNguyenLieu"]
            for row in pantry
            if row.get("trangThaiHan") in ("SAP_HET_HAN", "HET_HAN")
        }
        if not pantry_codes:
            return {"pantryCount": 0, "expiringCount": 0, "readyNow": [], "almostReady": []}

        profile = FirestoreProfileRepository(self.client).read(account_id)
        avoid_codes = {
            item["maNguyenLieu"]
            for key in ("diUng", "khongMuonAn")
            for item in profile.get(key, [])
        }
        blocked = set(self.preferences(account_id, "legacy_MonKhongThich"))
        rice_ids = {item["maMon"] for item in ComKem.danh_sach_ma()}
        _, ingredients, _ = self._catalog()
        seasoning_groups = {
            row.to_dict()["maNhom"]
            for row in self.client.collection("ingredient_groups").stream()
            if row.to_dict()["tenNhom"] == "Gia vị"
        }
        dishes, version_rows = current_recipe_catalog(self.client)
        ready, almost = [], []
        for dish in dishes:
            if dish["maMon"] in rice_ids or dish["maMon"] in blocked:
                continue
            if dish["trangThai"] != "CONG_KHAI" and not (
                dish["trangThai"] == "RIENG_TU" and dish.get("ownerAccountId") == account_id
            ):
                continue
            version = version_rows.get(str(dish["maPhienBan"]))
            if not version or version.get("trangThaiPhienBan", "HIEU_LUC") != "HIEU_LUC":
                continue
            leaves = version.get("nguyenLieu", version.get("ingredients", []))
            codes = [row["maNguyenLieu"] for row in leaves]
            if not codes or any(code in avoid_codes or code not in ingredients for code in codes):
                continue
            main = [
                code
                for code in codes
                if ingredients[code]["maNhom"] not in seasoning_groups
                and ingredients[code]["tenNguyenLieu"].strip().lower() != "nước lọc"
            ]
            have = [ingredients[code]["tenNguyenLieu"] for code in main if code in pantry_codes]
            if not have:
                continue
            missing = [
                ingredients[code]["tenNguyenLieu"] for code in main if code not in pantry_codes
            ]
            rescued = [
                ingredients[code]["tenNguyenLieu"]
                for code in main
                if code in expiring and code in pantry_codes
            ]
            item = {
                key: dish.get(key)
                for key in ("maMon", "tenMon", "loaiChayMan", "loaiMon", "duongDanAnh", "calo")
            }
            item.update(
                thoiGianNau=version.get("thoiGianNau"),
                soDaCo=len(have),
                tongChinh=len(main),
                daCo=have,
                conThieu=missing,
                giaiCuuSapHetHan=rescued,
            )
            if not missing:
                ready.append(item)
            elif len(missing) <= 2:
                almost.append(item)
        ready.sort(
            key=lambda item: (-len(item["giaiCuuSapHetHan"]), -item["soDaCo"], item["tenMon"])
        )
        almost.sort(
            key=lambda item: (
                -len(item["giaiCuuSapHetHan"]),
                len(item["conThieu"]),
                -item["soDaCo"],
                item["tenMon"],
            )
        )
        return {
            "pantryCount": len(pantry),
            "expiringCount": len(expiring),
            "readyNow": ready[:12],
            "almostReady": almost[:12],
        }
