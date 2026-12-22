"""Personal price overrides stored in Firestore using staged legacy keys."""

import datetime as dt
import unicodedata
from decimal import Decimal

from google.cloud import firestore
from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.firebase import legacy_document_id
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.sinh_vien.gia_ca_nhan.dich_vu import REGION_PRESETS, DichVuGiaCaNhan
from backend.app.sinh_vien.ho_so.firestore_repository import FirestoreProfileRepository


def _format_decimal(value):
    number = Decimal(str(value))
    return str(number.to_integral_value() if number == number.to_integral_value() else number)


class FirestorePersonalPriceRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)
        self.collection = client.collection("legacy_GiaNguyenLieuCaNhan")

    def _document(self, account_id, ingredient_id):
        return self.collection.document(legacy_document_id(account_id, ingredient_id))

    def _overrides(self, account_id):
        rows = self.collection.where(
            filter=FieldFilter("maTaiKhoan", "==", account_id)
        ).stream()
        return {row.to_dict()["maNguyenLieu"]: Decimal(row.to_dict()["giaCaNhan"]) for row in rows}

    def _catalog(self):
        snapshot = self.client.collection("catalog_detail_index").document("current").get()
        if not snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục. Vui lòng thử lại.")
        return snapshot.to_dict()

    def market_reports(self, account_id):
        catalog = self._catalog()
        ingredients = {row["maNguyenLieu"]: row for row in catalog["ingredients"]}
        units = {row["maDonVi"]: row["kyHieu"] for row in catalog["units"]}
        reports = [snap.to_dict() for snap in self.client.collection("legacy_BaoGiaThiTruong").where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream()]
        reports.sort(key=lambda row: row["maBaoGia"], reverse=True)
        items = []
        for row in reports[:30]:
            ingredient = ingredients.get(row["maNguyenLieu"])
            if ingredient is None or ingredient.get("maDonViTinhGia") not in units:
                continue
            items.append({key: row.get(key) for key in ("maBaoGia", "maNguyenLieu", "khuVuc", "ghiChu", "trangThai")}
                         | {"tenNguyenLieu": ingredient["tenNguyenLieu"], "donViTinhGia": units[ingredient["maDonViTinhGia"]], "giaDeXuat": str(row["giaDeXuat"]), "ngayTao": str(row["ngayTao"])})
        return {"items": items}

    def submit_market_report(self, account_id, ingredient_id, raw_price, region=None, note=None):
        price = DichVuGiaCaNhan.parse_gia(raw_price)
        if price is None:
            raise AuthError(422, "INVALID_PRICE", "Vui lòng nhập giá thị trường đề xuất.")
        reports = self.client.collection("legacy_BaoGiaThiTruong")
        sequence = self.client.collection("migration_meta").document("market_report_sequence")
        initial = max((row.to_dict()["maBaoGia"] for row in reports.stream()), default=0) + 1

        @firestore.transactional
        def save(txn):
            catalog = self.client.collection("catalog_detail_index").document("current").get(transaction=txn).to_dict() or {}
            ingredient = next((row for row in catalog.get("ingredients", []) if row["maNguyenLieu"] == ingredient_id and row.get("trangThai") == "DANG_SU_DUNG"), None)
            if not ingredient:
                raise AuthError(404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu đang sử dụng.")
            counter = sequence.get(transaction=txn)
            identity = max(initial, counter.to_dict().get("next_id", 1) if counter.exists else 1)
            txn.create(reports.document(legacy_document_id(identity)), {"maBaoGia": identity, "maTaiKhoan": account_id, "maNguyenLieu": ingredient_id,
                       "giaDeXuat": str(price), "khuVuc": (region or "").strip()[:120] or None, "ghiChu": (note or "").strip()[:200] or None,
                       "trangThai": "CHO_DUYET", "ngayTao": dt.datetime.now(dt.timezone.utc).isoformat()})
            txn.set(sequence, {"next_id": identity + 1})
            return {"maBaoGia": identity, "tenNguyenLieu": ingredient["tenNguyenLieu"], "giaDeXuat": str(price),
                    "message": f"Đã gửi báo giá chợ thực tế cho {ingredient['tenNguyenLieu']} để QTV xem xét!"}

        return save(self.client.transaction())

    def list(self, account_id, query=""):
        catalog = self._catalog()
        units = {row["maDonVi"]: row["kyHieu"] for row in catalog["units"]}
        groups = {
            row.to_dict()["maNhom"]: row.to_dict()["tenNhom"]
            for row in self.client.collection("ingredient_groups").stream()
        }
        overrides = self._overrides(account_id)
        factor = Decimal(FirestoreProfileRepository(self.client).read(account_id)["heSoGiaKhuVuc"])
        key = unicodedata.normalize("NFC", query or "").casefold().strip()
        rows = [
            row for row in catalog["ingredients"]
            if row["trangThai"] == "DANG_SU_DUNG"
            and row["giaThamChieu"] is not None
            and row["maDonViTinhGia"] in units
            and row["maNhom"] in groups
        ]
        order_snapshot = self.client.collection("catalog_price_order").document("current").get()
        if not order_snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục. Vui lòng thử lại.")
        rank = {code: index for index, code in enumerate(order_snapshot.to_dict()["ids"])}
        rows.sort(key=lambda row: (rank.get(row["maNguyenLieu"], len(rank)), row["maNguyenLieu"]))
        items = []
        for row in rows:
            if key and key not in unicodedata.normalize("NFC", row["tenNguyenLieu"]).casefold():
                continue
            code = row["maNguyenLieu"]
            reference = Decimal(row["giaThamChieu"])
            own = overrides.get(code)
            effective = DichVuGiaCaNhan.tinh_gia_hieu_luc(reference, own, factor)
            items.append({
                "maNguyenLieu": code,
                "tenNguyenLieu": row["tenNguyenLieu"],
                "tenNhom": groups[row["maNhom"]],
                "donViTinhGia": units[row["maDonViTinhGia"]],
                "giaThamChieu": _format_decimal(reference),
                "giaCaNhan": _format_decimal(own) if own is not None else None,
                "giaHieuLuc": _format_decimal(effective),
                "daTuyChinh": own is not None,
            })
        return {
            "heSoGiaKhuVuc": f"{factor:.2f}",
            "presets": REGION_PRESETS,
            "soLuongDaTuyChinh": len(overrides),
            "items": items,
        }

    def update_region(self, account_id, raw):
        factor = DichVuGiaCaNhan.parse_he_so(raw)
        FirestoreProfileRepository(self.client).write_fields(
            account_id, {"heSoGiaKhuVuc": f"{factor:.2f}"}
        )
        return {
            "heSoGiaKhuVuc": f"{factor:.2f}",
            "message": "Đã cập nhật mặt bằng giá khu vực cho tài khoản của bạn.",
        }

    def _ingredient(self, code):
        snapshot = self.client.collection("ingredients").document(code).get()
        ingredient = snapshot.to_dict() if snapshot.exists else None
        if ingredient is None or ingredient["trangThai"] == "NGUNG_SU_DUNG":
            raise AuthError(404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu phù hợp.")
        return ingredient

    def update_one(self, account_id, code, raw):
        value = DichVuGiaCaNhan.parse_gia(raw)
        self._ingredient(code)
        reference = self._document(account_id, code)
        if value is None:
            reference.delete()
        else:
            reference.set({
                "maTaiKhoan": account_id,
                "maNguyenLieu": code,
                "giaCaNhan": str(value),
                "ngayCapNhat": dt.datetime.now(dt.UTC).replace(tzinfo=None).isoformat(),
            })
        return {
            "maNguyenLieu": code,
            "giaCaNhan": str(value) if value is not None else None,
            "message": (
                "Đã lưu giá nguyên liệu cá nhân."
                if value is not None else "Đã khôi phục về giá tham chiếu hệ thống."
            ),
        }

    def update_batch(self, account_id, items):
        if not items or len(items) > 100:
            raise AuthError(422, "INVALID_BATCH", "Danh sách cập nhật giá phải từ 1 đến 100 nguyên liệu.")
        prepared = {}
        count = 0
        for item in items:
            code = str(item.get("maNguyenLieu") or "").strip()
            if not code:
                continue
            value = DichVuGiaCaNhan.parse_gia(item.get("giaCaNhan"))
            if value is None:
                continue
            self._ingredient(code)
            prepared[code] = value
            count += 1
        batch = self.client.batch()
        now = dt.datetime.now(dt.UTC).replace(tzinfo=None).isoformat()
        for code, value in prepared.items():
            batch.set(self._document(account_id, code), {
                "maTaiKhoan": account_id,
                "maNguyenLieu": code,
                "giaCaNhan": str(value),
                "ngayCapNhat": now,
            })
        batch.commit()
        return {"updated": count, "message": f"Đã cập nhật giá cá nhân cho {count} nguyên liệu."}

    def reset(self, account_id):
        rows = list(self.collection.where(
            filter=FieldFilter("maTaiKhoan", "==", account_id)
        ).stream())
        if len(rows) > 500:
            raise RuntimeError("Personal price count exceeds one Firestore batch")
        batch = self.client.batch()
        for row in rows:
            batch.delete(row.reference)
        batch.commit()
        return {
            "deleted": len(rows),
            "message": "Đã khôi phục toàn bộ nguyên liệu về giá tham chiếu hệ thống.",
        }
