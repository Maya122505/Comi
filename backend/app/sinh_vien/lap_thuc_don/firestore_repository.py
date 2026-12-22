"""Firestore planning context using the same pure planner as the SQL service."""

from decimal import Decimal

from google.cloud import firestore
from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.com_kem.com_kem import ComKem
from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.sinh_vien.gia_ca_nhan.dich_vu import DichVuGiaCaNhan
from backend.app.sinh_vien.ho_so.firestore_repository import FirestoreProfileRepository
from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning


class FirestorePlanningRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)

    def service(self, account_id):
        import datetime as dt

        service = planning.DichVuLapThucDon(None)
        service.tao_ngu_canh = lambda _account, _deadline: self.context(account_id)
        # Session/role/CSRF are checked by the Firestore router; writes lock their
        # documents inside Firestore transactions rather than SQL account locks.
        service._lock_account = lambda _account, write=False: None

        def existing(_account, start, end):
            return {
                (dt.date.fromisoformat(row["ngayAn"]), row["loaiBua"]): (int(row["chiPhi"]), row.get("ghiChu"))
                for snapshot in self.client.collection("outside_meals").where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream()
                for row in [snapshot.to_dict()]
                if start.isoformat() <= row["ngayAn"] <= end.isoformat()
            }

        service._existing_eatout = existing
        return service

    def checked(self, account_id, proof):
        return self.service(account_id).kiem_tra_ban_chon(account_id, proof)

    def context(self, account_id):
        profile = FirestoreProfileRepository(self.client).read(account_id)
        if not profile["complete"]:
            raise AuthError(
                409, "PROFILE_INCOMPLETE",
                "Vui lòng hoàn thiện ngân sách, dụng cụ và chế độ ăn trong Hồ sơ trước khi tạo thực đơn.",
            )
        catalog_snapshot = self.client.collection("catalog_detail_index").document("current").get()
        dishes = [snapshot.to_dict() for snapshot in self.client.collection("dishes").stream()]
        if not catalog_snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục món.")
        catalog = catalog_snapshot.to_dict()
        ingredients = {row["maNguyenLieu"]: row for row in catalog["ingredients"]}
        units = {row["maDonVi"]: row for row in catalog["units"]}
        tools = {row["maDungCu"] for row in profile["dungCu"]}
        avoid = {row["maNguyenLieu"] for group in ("diUng", "khongMuonAn") for row in profile[group]}
        pantry = {
            row.to_dict()["maNguyenLieu"] for row in self.client.collection("legacy_TuLanhSinhVien").where(
                filter=FieldFilter("maTaiKhoan", "==", account_id)
            ).stream()
        }
        favorites = {
            row.to_dict()["maMon"] for row in self.client.collection("legacy_MonYeuThich").where(
                filter=FieldFilter("maTaiKhoan", "==", account_id)
            ).stream()
        }
        blocked = {
            row.to_dict()["maMon"] for row in self.client.collection("legacy_MonKhongThich").where(
                filter=FieldFilter("maTaiKhoan", "==", account_id)
            ).stream()
        }
        own_sources = {
            row.to_dict()["maDeXuat"] for row in self.client.collection("legacy_DeXuatMon").where(
                filter=FieldFilter("maNguoiGui", "==", account_id)
            ).stream()
        }
        personal = {
            row.to_dict()["maNguyenLieu"]: Decimal(row.to_dict()["giaCaNhan"])
            for row in self.client.collection("legacy_GiaNguyenLieuCaNhan").where(
                filter=FieldFilter("maTaiKhoan", "==", account_id)
            ).stream()
        }
        factor = Decimal(profile["heSoGiaKhuVuc"])
        templates = {}
        recipe_minutes = {}
        for dish in dishes:
            owner = dish.get("maDeXuatNguon") in own_sources
            if dish.get("trangThai") != "CONG_KHAI" and not (dish.get("trangThai") == "RIENG_TU" and owner):
                continue
            if dish["maMon"] in blocked and not ComKem.la_mon_com(dish["maMon"]):
                continue
            for version in dish.get("phienBan", []):
                if version.get("trangThaiPhienBan") != "HIEU_LUC":
                    continue
                if not {row["maDungCu"] for row in version.get("dungCu", [])} <= tools:
                    continue
                leaves = []
                valid = True
                for entry in version.get("nguyenLieu", []):
                    ingredient = ingredients.get(entry["maNguyenLieu"])
                    if not ingredient or ingredient["trangThai"] != "DANG_SU_DUNG" or entry["maNguyenLieu"] in avoid:
                        valid = False
                        break
                    conversions = {row["maDonVi"]: Decimal(row["heSoQuyDoi"])
                                   for row in ingredient.get("donViQuyDoi", [])}
                    source_factor = conversions.get(entry["maDonVi"])
                    price_factor = conversions.get(ingredient["maDonViTinhGia"])
                    if (source_factor is None or source_factor <= 0 or price_factor is None or price_factor <= 0
                            or conversions.get(ingredient["maDonViChuan"]) != 1 or ingredient.get("giaThamChieu") is None):
                        valid = False
                        break
                    price = DichVuGiaCaNhan.tinh_gia_hieu_luc(
                        ingredient["giaThamChieu"], personal.get(entry["maNguyenLieu"]), factor
                    )
                    if price is None:
                        valid = False
                        break
                    source_quantity = Decimal(entry["soLuong"]) * (1 if ComKem.la_mon_com(dish["maMon"]) else int(profile.get("soNguoiAn") or 1))
                    if not 0 < source_quantity < Decimal("1000000000000000") or source_quantity.quantize(Decimal(".001")) != source_quantity:
                        valid = False
                        break
                    cost = QuyTacCongThuc.tinh_tien_dong_da_chot(
                        source_quantity * source_factor, price, price_factor
                    )
                    leaves.append({
                        "maNguyenLieu": entry["maNguyenLieu"],
                        "tenNguyenLieuChot": ingredient["tenNguyenLieu"],
                        "maDonViSoLuongChot": entry["maDonVi"],
                        "maDonViChuan": ingredient["maDonViChuan"],
                        "heSoNguon": source_factor,
                        "kyHieuDonViChot": units[entry["maDonVi"]]["kyHieu"],
                        "maDonViTinhGiaChot": ingredient["maDonViTinhGia"],
                        "soLuongChot": source_quantity,
                        "donGiaChot": price,
                        "heSoQuyDoiChot": price_factor,
                        "kyHieuDonViTinhGiaChot": units[ingredient["maDonViTinhGia"]]["kyHieu"],
                        "thanhTienChot": Decimal(0) if entry["maNguyenLieu"] in pantry else cost,
                    })
                if not valid or not leaves:
                    continue
                vid = version["maPhienBan"]
                templates[vid] = {
                    "maPhienBan": vid, "maMon": dish["maMon"], "tenMon": version["tenMon"],
                    "loaiChayMan": version["loaiChayMan"],
                    "meals": sorted(row["loaiBua"] for row in version.get("buaPhuHop", [])),
                    "loaiMon": version.get("loaiMon"), "duongDanAnh": version.get("duongDanAnh"),
                    "calo": version.get("calo"), "dam": float(version["dam"]) if version.get("dam") is not None else None,
                    "tinhBot": float(version["tinhBot"]) if version.get("tinhBot") is not None else None,
                    "chatBeo": float(version["chatBeo"]) if version.get("chatBeo") is not None else None,
                    "mucTieuDinhDuong": version.get("mucTieuDinhDuong"), "leaves": leaves,
                    "cost": sum((row["thanhTienChot"] for row in leaves), Decimal(0)),
                    "toolSnapshots": [(row["maDungCu"], row["tenDungCuChot"])
                                      for row in version.get("dungCu", [])],
                }
                recipe_minutes[vid] = NoiDungCongThuc.so_phut(version)
        rice_templates = {
            version_id: template for version_id, template in templates.items()
            if ComKem.la_mon_com(template.get("maMon"))
            and len(template["leaves"]) == 1
            and template["leaves"][0]["maNguyenLieu"] == "NL1386"
            and template["leaves"][0]["kyHieuDonViChot"] == "g"
            and template["loaiChayMan"] == "CHAY"
        }
        templates = {vid: template for vid, template in templates.items() if not ComKem.la_mon_com(template["maMon"])}
        return {
            "profile": profile,
            "profileBasis": {"budget": profile["nganSachTuan"], "people": profile["soNguoiAn"],
                             "diet": profile["cheDoAn"], "days": profile["ngayAnChay"],
                             "excludedDays": profile["ngayKhongAnChay"], "tools": sorted(tools),
                             "avoid": sorted(avoid), "lunarPolicy": "lunar-1-15-v1"},
            "budget": Decimal(profile["nganSachTuan"]), "templates": templates,
            "riceTemplates": rice_templates, "recipeMinutes": recipe_minutes,
            "reusableIngredients": set(ingredients) - avoid, "pantryIngredients": pantry,
            "favoriteDishes": favorites, "ownRecipeDishes": {dish["maMon"] for dish in dishes if dish.get("maDeXuatNguon") in own_sources},
        }

    def preview(self, account_id, start, requested, prefer_pantry, prefer_favorites, priority_order, eat_out_total=0, eat_out_meals=None):
        service = self.service(account_id)
        return service.xem_truoc(
            account_id, start, requested, Decimal(str(eat_out_total or 0)), prefer_pantry, prefer_favorites,
            eat_out_meals if eat_out_meals is not None else [], priority_order
        )

    def restore(self, account_id, proof):
        context, start, meals = self.checked(account_id, proof)
        return planning.DichVuLapThucDon.du_lieu_xem_truoc(
            context, account_id, start, meals
        )

    def alternatives(self, account_id, proof, meal_index, slot_index):
        _, _, _, choices = self.service(account_id).mon_thay_the(account_id, proof, meal_index, slot_index)
        return {"choices": [
            {key: value[key] for key in
             ("maPhienBan", "maMon", "tenMon", "loaiChayMan", "loaiMon", "duongDanAnh")}
            | {"chiPhi": str(value["cost"])} for value in choices
        ]}

    def swap(self, account_id, proof, meal_index, slot_index, version_id):
        return self.service(account_id).doi_mon(account_id, proof, meal_index, slot_index, version_id)

    def confirm(self, account_id, proof):
        claims = planning.DichVuLapThucDon.giai_ma(proof, account_id)
        context, start, checked_meals = self.checked(account_id, proof)
        claims["meals"] = checked_meals
        # A globally shared sequence is allocated in the same commit as the menu.
        # Bootstrap maxima include every account, not only the current owner.
        existing = [row.to_dict() for row in self.client.collection("menus").stream()]
        plan_id = max((int(row["maThucDon"]) for row in existing), default=0) + 1
        meal_id = max((int(meal["maBuaAn"]) for menu in existing for meal in menu.get("buaAn", [])), default=0) + 1
        lock_ref = self.client.collection("planning_confirm_locks").document(f"{account_id}-{start.isoformat()}")
        sequence_ref = self.client.collection("migration_meta").document("planning_sequence")
        bootstrap_plan, bootstrap_meal = plan_id, meal_id
        outside_rows = [row.to_dict() for row in self.client.collection("outside_meals").stream()]
        bootstrap_outside = max((int(row["maBuaAnNgoai"]) for row in outside_rows), default=0) + 1
        meal_docs = []
        for claim in claims["meals"]:
            multiplier = planning.DichVuLapThucDon.he_so_bua(claim)
            meal = {"maBuaAn": meal_id, "maThucDon": plan_id, "ngayAn": claim["date"],
                    "loaiBua": claim["loaiBua"], "daNau": False, "maDotMua": None,
                    "heSoNauGop": multiplier, "monTrongBua": [], "nguyenLieuKeHoach": []}
            for template in ComKem.cac_thanh_phan(context, claim):
                version_id = template["maPhienBan"]
                meal["monTrongBua"].append({"maBuaAn": meal_id, "maPhienBan": version_id})
                for leaf in template["leaves"]:
                    meal["nguyenLieuKeHoach"].append({
                        "maBuaAn": meal_id, "maPhienBan": version_id,
                        "maNguyenLieu": leaf["maNguyenLieu"],
                        "tenNguyenLieuChot": leaf["tenNguyenLieuChot"],
                        "kyHieuDonViChot": leaf["kyHieuDonViChot"],
                        "soLuongChot": str(leaf["soLuongChot"] * multiplier),
                        "thanhTienChot": str(leaf["thanhTienChot"] * multiplier),
                    })
            meal_docs.append(meal)
            meal_id += 1
        @firestore.transactional
        def save(txn):
            marker = lock_ref.get(transaction=txn)
            sequence = sequence_ref.get(transaction=txn)
            saved = list(self.client.collection("menus").where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream(transaction=txn))
            outside_saved = [row.to_dict() for row in self.client.collection("outside_meals").where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream(transaction=txn)]
            if marker.exists or any(row.to_dict()["ngayBatDauTuan"] == start.isoformat() for row in saved):
                raise AuthError(409, "WEEK_ALREADY_CONFIRMED", "Tuần này đã có thực đơn xác nhận. Không thể sửa hoặc ghi đè.")
            counters = sequence.to_dict() if sequence.exists else {}
            new_plan = max(bootstrap_plan, counters.get("next_plan", 1))
            next_meal = max(bootstrap_meal, counters.get("next_meal", 1))
            next_outside = max(bootstrap_outside, counters.get("next_outside", 1))
            import copy
            documents = copy.deepcopy(meal_docs)
            for offset, meal in enumerate(documents):
                meal["maThucDon"] = new_plan
                meal["maBuaAn"] = next_meal + offset
                for line in meal["monTrongBua"] + meal["nguyenLieuKeHoach"]:
                    line["maBuaAn"] = next_meal + offset
            txn.create(self.client.collection("menus").document(str(new_plan)), {
                "maThucDon": new_plan, "maTaiKhoan": account_id,
                "ngayBatDauTuan": start.isoformat(), "nganSachChot": str(context["budget"]), "buaAn": documents,
            })
            txn.set(sequence_ref, {"next_plan": new_plan + 1, "next_meal": next_meal + len(documents), "next_outside": next_outside + len(claims.get("eatOutDraft", []))})
            txn.set(lock_ref, {"maTaiKhoan": account_id, "start": start.isoformat(), "maThucDon": new_plan})
            for offset, entry in enumerate(claims.get("eatOutDraft", [])):
                existing_entry = next((row for row in outside_saved if row["ngayAn"] == entry["ngayAn"] and row["loaiBua"] == entry["loaiBua"]), None)
                key = existing_entry["maBuaAnNgoai"] if existing_entry else next_outside + offset
                ref = self.client.collection("outside_meals").document(str(key))
                payload = {
                    "maBuaAnNgoai": key, "maTaiKhoan": account_id, "ngayAn": entry["ngayAn"],
                    "loaiBua": entry["loaiBua"], "chiPhi": str(entry["chiPhi"]), "ghiChu": entry.get("ghiChu"),
                }
                if existing_entry:
                    txn.set(ref, payload)
                else:
                    txn.create(ref, payload)
            return new_plan

        plan_id = save(self.client.transaction())
        return {"maThucDon": plan_id, "start": start.isoformat(),
                "message": "Lưu thực đơn tuần thành công!"}
