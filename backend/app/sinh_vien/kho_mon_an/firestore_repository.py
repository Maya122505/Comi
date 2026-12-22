"""Firestore dish list using one compact server-side index document."""

import math
import unicodedata

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.sinh_vien.kho_mon_an.dich_vu import PAGE_SIZE


class FirestoreDishListRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)

    def list(self, account_id: int, query: str = "", page: int = 1):
        if type(account_id) is not int or account_id <= 0 or type(page) is not int or page <= 0:
            raise ValueError("Positive account ID and page are required")
        snapshot = self.client.collection("catalog_dish_index").document("current").get()
        if not snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải kho món. Vui lòng thử lại.")
        rows = snapshot.to_dict()["items"]
        visible = [
            {key: value for key, value in row.items() if key != "ownerAccountId"}
            for row in rows
            if row["trangThai"] == "CONG_KHAI"
            or (row["trangThai"] == "RIENG_TU" and row.get("ownerAccountId") == account_id)
        ]
        key = unicodedata.normalize("NFC", query).casefold().strip()
        if key:
            visible = [
                row for row in visible
                if key in unicodedata.normalize("NFC", row["tenMon"]).casefold()
            ]
        visible.sort(key=lambda row: row["maMon"])
        total = len(visible)
        offset = (page - 1) * PAGE_SIZE
        return {
            "items": visible[offset : offset + PAGE_SIZE],
            "page": page,
            "pageSize": PAGE_SIZE,
            "hasMore": offset + PAGE_SIZE < total,
            "total": total,
            "totalPages": math.ceil(total / PAGE_SIZE) if total else 1,
        }
