"""Read shopping-week overview from saved Firestore menus and batch snapshots."""

import datetime as dt
import re
from decimal import Decimal

from google.cloud import firestore
from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.firebase import legacy_document_id
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError, DichVuXacThuc
from backend.app.sinh_vien.di_cho.dich_vu import AGGREGATE_LABEL, DichVuDiCho
from backend.app.sinh_vien.gia_ca_nhan.dich_vu import DichVuGiaCaNhan
from backend.app.sinh_vien.gia_ca_nhan.firestore_repository import FirestorePersonalPriceRepository
from backend.app.sinh_vien.ho_so.firestore_repository import FirestoreProfileRepository
from backend.app.sinh_vien.thuc_don.dich_vu import DichVuThucDon


class FirestoreShoppingRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)

    def _rows(self, name, field, value):
        return [
            snapshot.to_dict()
            for snapshot in self.client.collection(name).where(
                filter=FieldFilter(field, "==", value)
            ).stream()
        ]

    def _owned_batch(self, account_id, batch_id, transaction=None):
        batch_ref = self.client.collection("shopping_batches").document(str(batch_id))
        batch_snapshot = batch_ref.get(transaction=transaction)
        batch = batch_snapshot.to_dict() if batch_snapshot.exists else None
        plan = None
        if batch:
            plan_ref = self.client.collection("menus").document(str(batch["maThucDon"]))
            plan_snapshot = plan_ref.get(transaction=transaction)
            plan = plan_snapshot.to_dict() if plan_snapshot.exists else None
        if not plan or plan["maTaiKhoan"] != account_id:
            raise AuthError(404, "BATCH_NOT_FOUND", "Không tìm thấy đợt mua của bạn.")
        return batch_ref, batch, plan

    def create(self, account_id, plan_id, name, meal_ids):
        if not meal_ids or len(set(meal_ids)) != len(meal_ids):
            raise AuthError(422, "INVALID_MEALS", "Vui lòng chọn bữa không trùng nhau.")
        transaction = self.client.transaction()

        @firestore.transactional
        def create_batch(txn):
            plan_ref = self.client.collection("menus").document(str(plan_id))
            plan_snapshot = plan_ref.get(transaction=txn)
            plan = plan_snapshot.to_dict() if plan_snapshot.exists else None
            if not plan or plan["maTaiKhoan"] != account_id:
                raise AuthError(404, "PLAN_NOT_FOUND", "Không tìm thấy kế hoạch đã xác nhận của bạn.")
            DichVuThucDon.kiem_tra_tuan_chua_khoa(plan["ngayBatDauTuan"])
            selected = [meal for meal in plan["buaAn"] if meal["maBuaAn"] in meal_ids]
            if len(selected) != len(meal_ids) or any(meal.get("maDotMua") is not None for meal in selected):
                raise AuthError(
                    409, "MEAL_ALLOCATION_CONFLICT",
                    "Có bữa đã phân bổ hoặc không thuộc kế hoạch. Vui lòng tải lại danh sách bữa.",
                )
            sources = []
            for meal in selected:
                for leaf in meal["nguyenLieuKeHoach"]:
                    sources.append({
                        **leaf,
                        "maBuaAn": meal["maBuaAn"],
                        "ngayAn": meal["ngayAn"],
                        "loaiBua": meal["loaiBua"],
                        "heSoNauGop": meal.get("heSoNauGop", 1),
                        "soLuongChot": Decimal(leaf["soLuongChot"]),
                        "thanhTienChot": Decimal(leaf["thanhTienChot"]),
                    })
            grouped = DichVuDiCho.gom_nhom_nguon(sources)
            if not grouped:
                raise AuthError(409, "INCOMPLETE_SHOPPING_SOURCE", "Bữa đã chọn thiếu dữ liệu nguyên liệu.")
            pantry_ids = {
                row["maNguyenLieu"] for row in self._rows("legacy_TuLanhSinhVien", "maTaiKhoan", account_id)
            }
            sequence_ref = self.client.collection("migration_meta").document("shopping_batch_sequence")
            sequence_snapshot = sequence_ref.get(transaction=txn)
            if sequence_snapshot.exists:
                batch_id = int(sequence_snapshot.to_dict()["next_id"])
            else:
                existing = [
                    int(row.to_dict()["maDotMua"])
                    for row in self.client.collection("shopping_batches").stream()
                    if row.to_dict().get("maDotMua") is not None
                ]
                batch_id = max(existing, default=0) + 1
            number = sum(1 for row in self.client.collection("shopping_batches").where(
                filter=FieldFilter("maThucDon", "==", plan_id)
            ).stream()) + 1
            start = dt.date.fromisoformat(plan["ngayBatDauTuan"])
            end = start + dt.timedelta(days=6)
            batch_name = name or f"Đợt {number} ({start:%d/%m/%Y} - {end:%d/%m/%Y})"
            checklist = [
                {"maNguyenLieu": code, "daMua": False, "daCoSan": code in pantry_ids}
                for code in sorted(grouped)
            ]
            batch_ref = self.client.collection("shopping_batches").document(str(batch_id))
            txn.set(batch_ref, {
                "maDotMua": batch_id, "maThucDon": plan_id, "tenDot": batch_name,
                "ngayMuaThucTe": None, "tongThucChi": None, "anhHoaDon": None,
                "nguyenLieuDot": checklist,
            })
            updated_meals = [dict(meal) for meal in plan["buaAn"]]
            for meal in updated_meals:
                if meal["maBuaAn"] in meal_ids:
                    meal["maDotMua"] = batch_id
            txn.update(plan_ref, {"buaAn": updated_meals})
            txn.set(sequence_ref, {"next_id": batch_id + 1})
            return batch_id

        batch_id = create_batch(transaction)
        return {"maDotMua": batch_id, "message": "Tạo đợt mua thành công!"}

    def save_actual(self, account_id, batch_id, amount, date):
        purchase_date = DichVuDiCho.kiem_tra_ngay_mua(date, thuc_te=True)
        transaction = self.client.transaction()

        @firestore.transactional
        def update(txn):
            batch_ref, _, plan = self._owned_batch(account_id, batch_id, txn)
            DichVuThucDon.kiem_tra_tuan_chua_khoa(plan["ngayBatDauTuan"])
            txn.update(batch_ref, {
                "tongThucChi": str(amount), "ngayMuaThucTe": purchase_date.isoformat()
            })

        update(transaction)
        return {"maDotMua": batch_id, "tongThucChi": str(amount),
                "ngayMuaThucTe": str(purchase_date)}

    def save_receipt(self, account_id, batch_id, path):
        clean_path = (path or "").strip() or None
        transaction = self.client.transaction()

        @firestore.transactional
        def update(txn):
            batch_ref, _, plan = self._owned_batch(account_id, batch_id, txn)
            DichVuThucDon.kiem_tra_tuan_chua_khoa(plan["ngayBatDauTuan"])
            if clean_path:
                is_upload = bool(re.fullmatch(r"/uploads/[0-9a-f]{64}\.(jpg|png|webp)", clean_path))
                is_asset = clean_path.startswith("/assets/") and ".." not in clean_path
                if not (is_upload or is_asset):
                    raise AuthError(422, "INVALID_RECEIPT_PATH", "Đường dẫn ảnh hóa đơn không hợp lệ.")
            txn.update(batch_ref, {"anhHoaDon": clean_path})

        update(transaction)
        return {"maDotMua": batch_id, "anhHoaDon": clean_path,
                "message": "Đã lưu ảnh hóa đơn!"}

    def update_ingredient(self, account_id, batch_id, ingredient_id,
                          purchased, available=False, add_to_pantry=False):
        if purchased and available:
            raise AuthError(422, "INVALID_STATE", "Nguyên liệu không thể vừa Đã có vừa Đã mua.")
        transaction = self.client.transaction()

        @firestore.transactional
        def update(txn):
            batch_ref, batch, plan = self._owned_batch(account_id, batch_id, txn)
            DichVuThucDon.kiem_tra_tuan_chua_khoa(plan["ngayBatDauTuan"])
            checklist = [dict(row) for row in batch["nguyenLieuDot"]]
            target = next((row for row in checklist if row["maNguyenLieu"] == ingredient_id), None)
            if target is None:
                raise AuthError(404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu trong đợt mua.")
            pantry_ref = None
            pantry_update = None
            if purchased and add_to_pantry:
                pantry_ref = self.client.collection("legacy_TuLanhSinhVien").document(
                    legacy_document_id(account_id, ingredient_id)
                )
                pantry_snapshot = pantry_ref.get(transaction=txn)
                pantry = pantry_snapshot.to_dict() if pantry_snapshot.exists else None
                ingredient_ref = self.client.collection("ingredients").document(ingredient_id)
                ingredient_snapshot = ingredient_ref.get(transaction=txn)
                ingredient = ingredient_snapshot.to_dict() if ingredient_snapshot.exists else None
                if ingredient is not None and ingredient.get("maDonViChuan") is not None:
                    units_ref = self.client.collection("catalog_detail_index").document("current")
                    units_snapshot = units_ref.get(transaction=txn)
                    if not units_snapshot.exists:
                        raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục. Vui lòng thử lại.")
                    symbols = {row["kyHieu"]: row["maDonVi"]
                               for row in units_snapshot.to_dict()["units"]}
                    factors = {
                        row["maDonVi"]: Decimal(row["heSoQuyDoi"])
                        for row in ingredient["donViQuyDoi"]
                    }
                    total = Decimal(0)
                    summable = True
                    for meal in plan["buaAn"]:
                        if meal.get("maDotMua") != batch_id:
                            continue
                        for source in meal["nguyenLieuKeHoach"]:
                            if source["maNguyenLieu"] != ingredient_id:
                                continue
                            factor = factors.get(symbols.get(source["kyHieuDonViChot"]))
                            if factor is None or factor <= 0:
                                summable = False
                                break
                            total += Decimal(source["soLuongChot"]) * factor
                        if not summable:
                            break
                    quantity = total.quantize(Decimal("0.001")) if summable and total > 0 else None
                    standard_unit = ingredient["maDonViChuan"]
                    now = DichVuXacThuc.gio_utc().isoformat()
                    if pantry is None:
                        pantry_update = {
                            "maTaiKhoan": account_id, "maNguyenLieu": ingredient_id,
                            "soLuong": str(quantity) if quantity is not None else None,
                            "maDonVi": standard_unit if quantity is not None else None,
                            "ghiChu": None, "hanSuDung": None, "ngayCapNhat": now,
                        }
                    elif quantity is not None:
                        if pantry["soLuong"] is not None and pantry["maDonVi"] == standard_unit:
                            quantity = (Decimal(pantry["soLuong"]) + total).quantize(Decimal("0.001"))
                            pantry_update = {"soLuong": str(quantity), "ngayCapNhat": now}
                        elif pantry["soLuong"] is None:
                            pantry_update = {"soLuong": str(quantity), "maDonVi": standard_unit,
                                             "ngayCapNhat": now}
            target["daMua"] = purchased
            target["daCoSan"] = available
            txn.update(batch_ref, {"nguyenLieuDot": checklist})
            if pantry_update is not None:
                if pantry is None:
                    txn.set(pantry_ref, pantry_update)
                else:
                    txn.update(pantry_ref, pantry_update)

        update(transaction)
        return {"maNguyenLieu": ingredient_id, "daMua": purchased,
                "daCoSan": available, "addedToPantry": bool(purchased and add_to_pantry)}

    def week(self, account_id: int, start: dt.date):
        end = start + dt.timedelta(days=6)
        outside = self._rows("outside_meals", "maTaiKhoan", account_id)
        total_outside = sum(
            (Decimal(row["chiPhi"]) for row in outside
             if start.isoformat() <= row["ngayAn"] <= end.isoformat()),
            Decimal(0),
        )
        result = {
            "start": str(start),
            "plan": None,
            "batches": [],
            "unallocatedMeals": [],
            "eatOutTotal": str(int(total_outside)),
        }
        plans = [
            row for row in self._rows("menus", "maTaiKhoan", account_id)
            if row["ngayBatDauTuan"] == start.isoformat()
        ]
        if not plans:
            return result
        if len(plans) != 1:
            raise RuntimeError("Multiple saved menus for one account and week")
        plan = plans[0]
        result["plan"] = {
            "maThucDon": plan["maThucDon"],
            "nganSachChot": str(plan["nganSachChot"]),
        }
        meals = sorted(plan["buaAn"], key=lambda row: (row["ngayAn"], row["maBuaAn"]))
        unallocated = [meal for meal in meals if meal.get("maDotMua") is None]
        versions = {}
        if unallocated:
            snapshot = self.client.collection("catalog_version_index").document("current").get()
            if not snapshot.exists:
                raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải công thức. Vui lòng thử lại.")
            versions = snapshot.to_dict()["versions"]
        for meal in unallocated:
            names = [
                versions[str(link["maPhienBan"])]["tenMon"]
                for link in meal["monTrongBua"]
                if str(link["maPhienBan"]) in versions
            ]
            result["unallocatedMeals"].append({
                "maBuaAn": meal["maBuaAn"],
                "date": str(meal["ngayAn"]),
                "loaiBua": meal["loaiBua"],
                "dishes": names,
            })
        batches = self._rows("shopping_batches", "maThucDon", plan["maThucDon"])
        batches.sort(key=lambda row: row["maDotMua"])
        by_batch = {}
        for meal in meals:
            if meal.get("maDotMua") is not None:
                by_batch.setdefault(meal["maDotMua"], []).extend(meal["nguyenLieuKeHoach"])
        for batch in batches:
            sources = by_batch.get(batch["maDotMua"], [])
            if not sources:
                raise AuthError(409, "INCOMPLETE_SHOPPING_SOURCE", "Đợt mua thiếu nguồn nguyên liệu.")
            estimate = sum((Decimal(row["thanhTienChot"]) for row in sources), Decimal(0))
            result["batches"].append({
                "maDotMua": batch["maDotMua"],
                "tenDot": batch["tenDot"],
                "tongDuToan": str(estimate),
                "tongThucChi": str(batch["tongThucChi"])
                if batch["tongThucChi"] is not None else None,
            })
        return result

    def detail(self, account_id: int, batch_id: int):
        _, batch, plan = self._owned_batch(account_id, batch_id)
        checklist = sorted(batch["nguyenLieuDot"], key=lambda row: row["maNguyenLieu"])
        meals = [row for row in plan["buaAn"] if row.get("maDotMua") == batch_id]
        version_snapshot = self.client.collection("catalog_version_index").document("current").get()
        if not version_snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải công thức. Vui lòng thử lại.")
        versions = version_snapshot.to_dict()["versions"]
        sources = []
        for meal in meals:
            for leaf in meal["nguyenLieuKeHoach"]:
                version = versions.get(str(leaf["maPhienBan"]))
                if version is None:
                    continue
                sources.append({
                    **leaf,
                    "maBuaAn": meal["maBuaAn"],
                    "ngayAn": meal["ngayAn"],
                    "loaiBua": meal["loaiBua"],
                    "heSoNauGop": meal.get("heSoNauGop", 1),
                    "tenMon": version["tenMon"],
                })
        sources.sort(key=lambda row: (row["maBuaAn"], row["maPhienBan"], row["maNguyenLieu"]))
        decimal_sources = [
            {**row, "soLuongChot": Decimal(row["soLuongChot"]),
             "thanhTienChot": Decimal(row["thanhTienChot"])}
            for row in sources
        ]
        grouped = DichVuDiCho.gom_nhom_nguon(decimal_sources)
        if not grouped or set(grouped) != {row["maNguyenLieu"] for row in checklist}:
            raise AuthError(409, "SHOPPING_HISTORY_MISMATCH", "Checklist không khớp nguồn nguyên liệu đã chốt.")
        catalog_snapshot = self.client.collection("catalog_detail_index").document("current").get()
        if not catalog_snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục. Vui lòng thử lại.")
        catalog = catalog_snapshot.to_dict()
        ingredients = {row["maNguyenLieu"]: row for row in catalog["ingredients"]}
        groups = {
            row.to_dict()["maNhom"]: row.to_dict()["tenNhom"]
            for row in self.client.collection("ingredient_groups").stream()
        }
        units = {row["maDonVi"]: row["kyHieu"] for row in catalog["units"]}
        profile = FirestoreProfileRepository(self.client).read(account_id)
        price_factor = Decimal(profile["heSoGiaKhuVuc"])
        personal_prices = FirestorePersonalPriceRepository(self.client)._overrides(account_id)
        pantry_rows = self._rows("legacy_TuLanhSinhVien", "maTaiKhoan", account_id)
        pantry = {}
        for row in pantry_rows:
            quantity = row["soLuong"]
            label = None
            if quantity is not None:
                normalized = format(Decimal(str(quantity)).normalize(), "f")
                if "." in normalized:
                    normalized = normalized.rstrip("0").rstrip(".")
                label = f"{normalized} {units.get(row['maDonVi'], '')}".strip()
            pantry[row["maNguyenLieu"]] = label
        def source_amount(row):
            return DichVuDiCho._gia_goc_nguon(row, {}, {}, {})
        total = sum((source_amount(row) for row in decimal_sources), Decimal(0))
        remaining = sum(
            (source_amount(source) for row in checklist if not row["daCoSan"]
             for source in grouped[row["maNguyenLieu"]]), Decimal(0)
        )
        result = {
            "maDotMua": batch_id,
            "tenDot": batch["tenDot"],
            "ngayMuaThucTe": str(batch["ngayMuaThucTe"]) if batch["ngayMuaThucTe"] else None,
            "tongThucChi": str(batch["tongThucChi"])
            if batch["tongThucChi"] is not None else None,
            "anhHoaDon": batch.get("anhHoaDon"),
            "tongDuToan": str(total),
            "done": sum(bool(row["daMua"]) for row in checklist),
            "available": sum(bool(row["daCoSan"]) for row in checklist),
            "needed": sum(not row["daMua"] and not row["daCoSan"] for row in checklist),
            "tongCanChiDuKien": str(remaining),
            "total": len(checklist),
            "meals": [{"date": str(row["ngayAn"]), "loaiBua": row["loaiBua"]} for row in meals],
            "ingredients": [],
        }
        for row in checklist:
            code = row["maNguyenLieu"]
            source_rows = grouped[code]
            names = {source["tenNguyenLieuChot"] for source in source_rows}
            ingredient = ingredients[code]
            effective = DichVuGiaCaNhan.tinh_gia_hieu_luc(
                ingredient["giaThamChieu"], personal_prices.get(code), price_factor
            )
            result["ingredients"].append({
                "maNguyenLieu": code,
                "displayLabel": next(iter(names)) if len(names) == 1 else AGGREGATE_LABEL,
                "group": {"id": ingredient["maNhom"], "name": groups[ingredient["maNhom"]]},
                "isAggregateLabel": len(names) > 1,
                "quantitySummary": DichVuDiCho.tong_hop_so_luong(source_rows),
                "thanhTienDuKien": str(sum(source_amount(source) for source in source_rows)),
                "giaHieuLuc": str(effective) if effective is not None else None,
                "daMua": row["daMua"],
                "daCoSan": row["daCoSan"],
                "trongTuLanh": code in pantry,
                "soLuongTrongKho": pantry.get(code),
                "sources": [
                    {key: str(value) if isinstance(value, (Decimal, dt.date)) else value
                     for key, value in source.items()}
                    for source in source_rows
                ],
            })
        return result
