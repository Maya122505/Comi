"""Firestore equivalent of the current student dish-detail read contract."""

from decimal import Decimal

from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.com_kem.com_kem import ComKem
from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.firebase import legacy_document_id
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.sinh_vien.gia_ca_nhan.dich_vu import DichVuGiaCaNhan
from backend.app.sinh_vien.ho_so.firestore_repository import FirestoreProfileRepository


class FirestoreDishDetailRepository:
    def __init__(self, client):
        self.client = client

    def _catalog(self):
        snapshot = self.client.collection("catalog_detail_index").document("current").get()
        if not snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải kho món. Vui lòng thử lại.")
        return snapshot.to_dict()

    def _proposal(self, proposal_id):
        snapshot = self.client.collection("legacy_DeXuatMon").document(
            legacy_document_id(proposal_id)
        ).get()
        return snapshot.to_dict() if snapshot.exists else None

    def _personal_prices(self, account_id):
        rows = self.client.collection("legacy_GiaNguyenLieuCaNhan").where(
            filter=FieldFilter("maTaiKhoan", "==", account_id)
        ).stream()
        return {row.to_dict()["maNguyenLieu"]: Decimal(row.to_dict()["giaCaNhan"]) for row in rows}

    def detail(self, account_id: int, dish_id: int):
        if type(account_id) is not int or account_id <= 0 or type(dish_id) is not int or dish_id <= 0:
            raise ValueError("Positive account and dish IDs are required")
        if ComKem.la_mon_com(dish_id):
            raise AuthError(
                404, "CATALOG_DISH_UNAVAILABLE", "Phần cơm được chọn tại màn hình lập thực đơn."
            )
        snapshot = self.client.collection("dishes").document(str(dish_id)).get()
        dish = snapshot.to_dict() if snapshot.exists else None
        proposal = None
        if dish and dish["trangThai"] == "RIENG_TU" and dish.get("maDeXuatNguon"):
            proposal = self._proposal(dish["maDeXuatNguon"])
        visible = bool(
            dish and (
                dish["trangThai"] == "CONG_KHAI"
                or (
                    dish["trangThai"] == "RIENG_TU"
                    and proposal and proposal["maNguoiGui"] == account_id
                )
            )
        )
        if not visible:
            raise AuthError(
                404, "CATALOG_DISH_UNAVAILABLE",
                "Món không còn trong kho đang phục vụ. Vui lòng tải lại danh sách.",
            )
        versions = [
            version for version in dish["phienBan"]
            if version["trangThaiPhienBan"] == "HIEU_LUC"
        ]
        if not versions:
            raise AuthError(
                409, "CATALOG_VERSION_MISSING", "Món thiếu công thức hiện hành. Vui lòng thử lại sau."
            )
        if len(versions) != 1:
            raise RuntimeError(f"Dish {dish_id} has multiple current versions")
        version = versions[0]
        catalog = self._catalog()
        ingredients = {row["maNguyenLieu"]: row for row in catalog["ingredients"]}
        units = {row["maDonVi"]: row["kyHieu"] for row in catalog["units"]}
        tools = {row["maDungCu"]: row for row in catalog["tools"]}
        profile = FirestoreProfileRepository(self.client).read(account_id)
        price_factor = Decimal(profile["heSoGiaKhuVuc"])
        personal_prices = self._personal_prices(account_id)
        avoid_map = {
            row["maNguyenLieu"]: label
            for group, label in (("diUng", "DI_UNG"), ("khongMuonAn", "KHONG_MUON_AN"))
            for row in profile[group]
        }
        recipe_rows = [
            (entry, ingredients[entry["maNguyenLieu"]])
            for entry in version["nguyenLieu"]
            if entry["maNguyenLieu"] in ingredients and entry["maDonVi"] in units
        ]
        recipe_rows.sort(key=lambda item: item[0]["maNguyenLieu"])
        ingredient_rows = []
        total = Decimal(0)
        avoid_count = 0
        for entry, ingredient in recipe_rows:
            code = entry["maNguyenLieu"]
            own_price = personal_prices.get(code)
            ref_price = ingredient["giaThamChieu"]
            effective_price = DichVuGiaCaNhan.tinh_gia_hieu_luc(
                ref_price, own_price, price_factor
            )
            factors = {
                row["maDonVi"]: Decimal(row["heSoQuyDoi"])
                for row in ingredient["donViQuyDoi"]
            }
            source_factor = factors.get(entry["maDonVi"])
            price_factor_unit = factors.get(ingredient["maDonViTinhGia"])
            cost = None
            if (
                effective_price is not None and source_factor and price_factor_unit
                and source_factor > 0 and price_factor_unit > 0
            ):
                standard_quantity = Decimal(entry["soLuong"]) * source_factor
                cost = QuyTacCongThuc.tinh_tien_dong_da_chot(
                    standard_quantity, effective_price, price_factor_unit
                )
                total += cost
            avoid_type = avoid_map.get(code)
            if avoid_type:
                avoid_count += 1
            substitutes = []
            group = ingredient.get("nhomThayThe")
            if group:
                for peer in catalog["ingredients"]:
                    if (
                        peer["maNguyenLieu"] == code or peer.get("nhomThayThe") != group
                        or peer["trangThai"] != "DANG_SU_DUNG"
                    ):
                        continue
                    peer_code = peer["maNguyenLieu"]
                    peer_price = DichVuGiaCaNhan.tinh_gia_hieu_luc(
                        peer["giaThamChieu"], personal_prices.get(peer_code), price_factor
                    )
                    substitutes.append({
                        "maNguyenLieu": peer_code,
                        "tenNguyenLieu": peer["tenNguyenLieu"],
                        "giaHieuLuc": str(peer_price) if peer_price is not None else None,
                        "donViTinhGia": units.get(peer["maDonViTinhGia"], ""),
                        "canTranh": peer_code in avoid_map,
                    })
                substitutes.sort(key=lambda row: (
                    row["canTranh"],
                    Decimal(row["giaHieuLuc"]) if row["giaHieuLuc"] is not None else Decimal(10**12),
                    row["tenNguyenLieu"],
                ))
                substitutes = substitutes[:4]
            ingredient_rows.append({
                "maNguyenLieu": code,
                "maDonVi": entry["maDonVi"],
                "tenNguyenLieu": ingredient["tenNguyenLieu"],
                "soLuong": str(entry["soLuong"]),
                "donVi": units[entry["maDonVi"]],
                "duongDanAnh": ingredient["duongDanAnh"],
                "laNguyenLieuRieng": ingredient["trangThai"] == "RIENG_TU",
                "giaThamChieu": str(ref_price) if ref_price is not None else None,
                "giaHieuLuc": str(effective_price) if effective_price is not None else None,
                "donViTinhGia": units.get(ingredient["maDonViTinhGia"], ""),
                "daTuyChinhGia": own_price is not None,
                "thanhTienDuKien": str(cost) if cost is not None else None,
                "canTranh": avoid_type is not None,
                "loaiCanTranh": avoid_type,
                "thayThe": substitutes,
            })
        tool_rows = [
            (row, tools[row["maDungCu"]])
            for row in version["dungCu"] if row["maDungCu"] in tools
        ]
        tool_rows.sort(key=lambda item: item[0]["maDungCu"])
        meal_types = [row["loaiBua"] for row in version["buaPhuHop"]]
        if not ingredient_rows or not tool_rows or not meal_types:
            raise AuthError(
                409, "CATALOG_RECIPE_INCOMPLETE", "Công thức hiện hành thiếu dữ liệu. Vui lòng thử lại sau."
            )
        extra = {}
        if dish["trangThai"] == "RIENG_TU" and proposal is not None:
            extra = {
                "laMonRiengCuaToi": True,
                "maDeXuatNguon": proposal["maDeXuat"],
                "trangThaiDuyetNguon": proposal["trangThaiDuyet"],
                "lyDoTuChoiNguon": proposal["lyDoTuChoi"],
                "dungCuIds": [
                    row["maDungCu"] for row, tool in tool_rows if tool["trangThai"] != "RIENG_TU"
                ],
                "dungCuMoi": [
                    row["tenDungCuChot"] for row, tool in tool_rows if tool["trangThai"] == "RIENG_TU"
                ],
            }
        recipe_content = dict(version)
        for field in ("dam", "tinhBot", "chatBeo"):
            if recipe_content.get(field) is not None:
                recipe_content[field] = Decimal(str(recipe_content[field]))
        return {
            "maMon": dish_id,
            "maPhienBan": version["maPhienBan"],
            "trangThai": dish["trangThai"],
            "tenMon": version["tenMon"],
            "loaiChayMan": version["loaiChayMan"],
            "loaiMon": version["loaiMon"],
            "duongDanAnh": version["duongDanAnh"],
            **NoiDungCongThuc.cac_truong(recipe_content),
            "buaAn": meal_types,
            "chiPhiDuKien": str(total),
            "coNguyenLieuCanTranh": avoid_count > 0,
            "soNguyenLieuCanTranh": avoid_count,
            "ingredients": ingredient_rows,
            "tools": [row["tenDungCuChot"] for row, _ in tool_rows],
            **extra,
        }
