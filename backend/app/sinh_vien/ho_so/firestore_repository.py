"""Firestore profile document mapping for the staged SQL-to-Firestore migration.

This repository is not wired into the live API until authentication and catalog
repositories have equivalent behavior. It keeps a student's profile in one
document, avoiding multi-collection reads for the profile screen.
"""

from decimal import Decimal

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError

DEFAULT_PROFILE = {
    "nganSachTuan": None,
    "soNguoiAn": 1,
    "cheDoAn": None,
    "mucTieuDinhDuong": None,
    "mucTieuCaloNgay": None,
    "doiTuongSuDung": "SINH_VIEN",
    "cheDoSucKhoe": "BINH_THUONG",
    "heSoGiaKhuVuc": "1.00",
    "ngayAnChay": [],
    "ngayKhongAnChay": [],
    "dungCu": [],
    "diUng": [],
    "khongMuonAn": [],
    "complete": False,
}


def profile_from_document(document):
    """Return the existing GET /api/profile shape from one Firestore document."""
    result = {key: value.copy() if isinstance(value, list) else value for key, value in DEFAULT_PROFILE.items()}
    if not document:
        return result
    for key in result:
        if key in document and key != "complete":
            result[key] = document[key]
    if result["nganSachTuan"] is not None:
        result["nganSachTuan"] = str(result["nganSachTuan"])
    region_factor = result["heSoGiaKhuVuc"]
    result["heSoGiaKhuVuc"] = (
        f"{Decimal(str(region_factor)):.2f}" if region_factor is not None else "1.00"
    )
    result["complete"] = bool(
        result["nganSachTuan"] and result["cheDoAn"] and result["dungCu"]
    )
    return result


class FirestoreProfileRepository(KhoDuLieuFirestoreCoSo):
    """One profile read per screen; writes merge only the edited field group."""

    def __init__(self, client):
        super().__init__(client)

    def _document(self, account_id: int):
        if type(account_id) is not int or account_id <= 0:
            raise ValueError("A positive account ID is required")
        return self.client.collection("profiles").document(str(account_id))

    def read(self, account_id: int):
        snapshot = self._document(account_id).get()
        return profile_from_document(snapshot.to_dict() if snapshot.exists else None)

    def write_fields(self, account_id: int, fields: dict):
        """Merge validated fields after the API layer has checked auth and catalog IDs."""
        allowed = set(DEFAULT_PROFILE) - {"complete"}
        if not fields or set(fields) - allowed:
            raise ValueError("Unknown or empty profile field set")
        self._document(account_id).set(fields, merge=True)

    def _catalog(self, kind):
        snapshot = self.client.collection("catalog_profile_index").document(kind).get()
        if not snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục. Vui lòng thử lại.")
        return snapshot.to_dict()["items"]

    @staticmethod
    def _selected_rows(ids, catalog, key, fields):
        if len(ids) != len(set(ids)):
            raise AuthError(
                422, "DUPLICATE_SELECTION",
                "Danh sách có mục trùng lặp. Vui lòng kiểm tra lại.",
            )
        found = {row[key]: row for row in catalog}
        if set(ids) - set(found):
            raise AuthError(
                422, "INVALID_SELECTION",
                "Danh sách đã thay đổi hoặc có mục không hợp lệ. Vui lòng tải lại.",
            )
        return [
            {field: found[item][field] for field in fields}
            for item in sorted(ids)
        ]

    def save(self, account_id: int, kind: str, data: dict):
        """Mirror the existing profile API's five independent update groups."""
        if kind == "budget":
            fields = {"nganSachTuan": f"{Decimal(str(data['nganSachTuan'])):.2f}"}
            if data.get("soNguoiAn") is not None:
                fields["soNguoiAn"] = data["soNguoiAn"]
        elif kind == "tools":
            fields = {
                "dungCu": self._selected_rows(
                    data["dungCu"], self._catalog("tools"), "maDungCu",
                    ("maDungCu", "tenDungCu"),
                )
            }
        elif kind == "diet":
            flexible = data["cheDoAn"] == "CHAY_LINH_HOAT"
            days = data["ngayAnChay"] if flexible else []
            excluded = data.get("ngayKhongAnChay", []) if flexible else []
            dates = {day.isoformat() if hasattr(day, "isoformat") else day for day in days}
            omitted = {
                day.isoformat() if hasattr(day, "isoformat") else day for day in excluded
            }
            if dates & omitted:
                raise AuthError(
                    422, "CONFLICTING_DAYS",
                    "Một ngày không thể vừa chọn vừa bỏ ăn chay.",
                )
            fields = {
                "cheDoAn": data["cheDoAn"],
                "ngayAnChay": sorted(dates),
                "ngayKhongAnChay": sorted(omitted),
            }
        elif kind == "avoid":
            catalog = self._catalog("ingredients")
            fields = {
                group: self._selected_rows(
                    data[group], catalog, "maNguyenLieu",
                    ("maNguyenLieu", "tenNguyenLieu", "trangThai"),
                )
                for group in ("diUng", "khongMuonAn")
            }
        elif kind == "nutrition":
            fields = {
                "mucTieuDinhDuong": data.get("mucTieuDinhDuong"),
                "mucTieuCaloNgay": data.get("mucTieuCaloNgay"),
            }
            if data.get("doiTuongSuDung"):
                fields["doiTuongSuDung"] = data["doiTuongSuDung"]
            if data.get("cheDoSucKhoe"):
                fields["cheDoSucKhoe"] = data["cheDoSucKhoe"]
        else:
            raise ValueError("Unknown profile update group")
        self.write_fields(account_id, fields)
        return self.read(account_id)
