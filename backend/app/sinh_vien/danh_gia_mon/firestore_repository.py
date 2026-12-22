"""Firestore repository for dish ratings."""

import re

from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.firebase import legacy_document_id
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError, DichVuXacThuc

VALID_IMAGE = re.compile(r"^/uploads/[0-9a-f]{64}\.(jpg|png|webp)$")


class FirestoreDishReviewRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)

    def _dish(self, dish_id):
        snapshot = self.client.collection("dishes").document(str(dish_id)).get()
        dish = snapshot.to_dict() if snapshot.exists else None
        if not dish or dish.get("trangThai") not in ("CONG_KHAI", "RIENG_TU"):
            raise AuthError(404, "DISH_NOT_FOUND", "Không tìm thấy món ăn.")

    def list(self, dish_id, account_id):
        self._dish(dish_id)
        rows = [row.to_dict() for row in self.client.collection("legacy_DanhGiaMonAn").where(
            filter=FieldFilter("maMon", "==", dish_id)
        ).stream()]
        rows.sort(key=lambda row: row.get("ngayCapNhat") or "", reverse=True)
        items = []
        for row in rows:
            account = self.client.collection("accounts").document(str(row["maTaiKhoan"])).get().to_dict() or {}
            items.append({"maDanhGiaMon": row["maDanhGiaMon"], "hoTen": account.get("hoTen", ""),
                          "soSao": int(row["soSao"]), "binhLuan": row.get("binhLuan"),
                          "duongDanAnh": row.get("duongDanAnh"), "ngayCapNhat": row.get("ngayCapNhat"),
                          "laCuaToi": row["maTaiKhoan"] == account_id})
        return {"maMon": dish_id,
                "averageRating": round(sum(row["soSao"] for row in rows) / len(rows), 1) if rows else None,
                "totalReviews": len(rows),
                "myReview": next((row for row in items if row["laCuaToi"]), None), "items": items}

    def save(self, account_id, dish_id, stars, comment, photo):
        self._dish(dish_id)
        clean_comment = comment.strip()[:1000] if comment and comment.strip() else None
        clean_photo = photo.strip()[:500] if photo and photo.strip() else None
        if clean_photo and not VALID_IMAGE.fullmatch(clean_photo):
            raise AuthError(422, "INVALID_IMAGE_PATH", "Đường dẫn ảnh đánh giá không hợp lệ.")
        rows = [row.to_dict() for row in self.client.collection("legacy_DanhGiaMonAn").where(
            filter=FieldFilter("maTaiKhoan", "==", account_id)
        ).stream()]
        existing = next((row for row in rows if row["maMon"] == dish_id), None)
        review_id = existing["maDanhGiaMon"] if existing else max(
            (row.get("maDanhGiaMon", 0) for row in self.client.collection("legacy_DanhGiaMonAn").stream()),
            default=0,
        ) + 1
        self.client.collection("legacy_DanhGiaMonAn").document(legacy_document_id(review_id)).set({
            "maDanhGiaMon": review_id, "maTaiKhoan": account_id, "maMon": dish_id,
            "soSao": stars, "binhLuan": clean_comment, "duongDanAnh": clean_photo,
            "ngayCapNhat": DichVuXacThuc.gio_utc().isoformat(),
        })
        result = self.list(dish_id, account_id)
        result["message"] = "Đã lưu đánh giá món ăn của bạn!"
        return result
