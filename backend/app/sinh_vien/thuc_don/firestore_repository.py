"""Read a confirmed week from compact Firestore menus and immutable snapshots."""

import datetime as dt
from copy import deepcopy
from decimal import ROUND_HALF_UP, Decimal

from google.cloud import firestore
from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.com_kem.com_kem import STAPLE_TYPES, ComKem
from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
from backend.app.dung_chung.firebase import legacy_document_id
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo
from backend.app.sinh_vien.ho_so.firestore_repository import FirestoreProfileRepository
from backend.app.sinh_vien.thuc_don.dich_vu import DichVuThucDon


class FirestoreMenuRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)

    def _owned(self, collection_name, account_id):
        rows = self.client.collection(collection_name).where(
            filter=FieldFilter("maTaiKhoan", "==", account_id)
        ).stream()
        return [snapshot.to_dict() for snapshot in rows]

    def _versions(self):
        snapshot = self.client.collection("catalog_version_index").document("current").get()
        if not snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải công thức. Vui lòng thử lại.")
        return snapshot.to_dict()["versions"]

    def _owned_meal(self, account_id, meal_id, transaction=None):
        for menu_snapshot in self.client.collection("menus").where(
            filter=FieldFilter("maTaiKhoan", "==", account_id)
        ).stream():
            menu = menu_snapshot.to_dict()
            for meal in menu["buaAn"]:
                if meal["maBuaAn"] == meal_id:
                    return menu_snapshot.reference, menu, meal
        raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")

    def recipe(self, account_id: int, meal_id: int, version_id: int):
        _, _, meal = self._owned_meal(account_id, meal_id)
        link = next((row for row in meal["monTrongBua"] if row["maPhienBan"] == version_id), None)
        if link is None:
            raise AuthError(404, "RECIPE_NOT_FOUND", "Không tìm thấy công thức trong thực đơn của bạn.")
        version = self._versions().get(str(version_id))
        if version is None:
            raise AuthError(409, "INCOMPLETE_PLAN_SNAPSHOT", "Thực đơn đã lưu thiếu dữ liệu lịch sử.")
        leaves = sorted(
            (row for row in meal["nguyenLieuKeHoach"] if row["maPhienBan"] == version_id),
            key=lambda row: row["maNguyenLieu"],
        )
        tools = [row["tenDungCuChot"] for row in version["dungCu"]]
        if not leaves or not tools:
            raise AuthError(409, "INCOMPLETE_PLAN_SNAPSHOT", "Công thức đã lưu thiếu dữ liệu lịch sử.")
        content = dict(version)
        for field in ("dam", "tinhBot", "chatBeo"):
            if content.get(field) is not None:
                content[field] = Decimal(str(content[field]))
        return {
            "tenMon": version["tenMon"],
            "loaiChayMan": version["loaiChayMan"],
            "loaiMon": version["loaiMon"],
            "duongDanAnh": version["duongDanAnh"],
            **NoiDungCongThuc.cac_truong(content),
            "ingredients": [
                {"tenNguyenLieu": row["tenNguyenLieuChot"],
                 "soLuong": str(row["soLuongChot"]), "donVi": row["kyHieuDonViChot"]}
                for row in leaves
            ],
            "tools": tools,
        }

    def mark_cooked(self, account_id: int, meal_id: int, value: bool):
        meal_ref, _, _ = self._owned_meal(account_id, meal_id)

        @firestore.transactional
        def save(txn):
            menu, meal = self._read_meal(txn, meal_ref, account_id, meal_id)
            DichVuThucDon.kiem_tra_tuan_chua_khoa(meal["ngayAn"])
            meal["daNau"] = value
            txn.update(meal_ref, {"buaAn": menu["buaAn"]})

        save(self.client.transaction())
        return {"maBuaAn": meal_id, "daNau": value}

    @staticmethod
    def _read_meal(txn, ref, account_id, meal_id):
        snapshot = ref.get(transaction=txn)
        menu = snapshot.to_dict() if snapshot.exists else None
        if menu and menu.get("maTaiKhoan") == account_id:
            for meal in menu["buaAn"]:
                if meal["maBuaAn"] == meal_id:
                    return menu, meal
        raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")

    def _edit_batch(self, txn, meal, action):
        batch_id = meal.get("maDotMua")
        if batch_id is None:
            return None, None
        ref = self.client.collection("shopping_batches").document(str(batch_id))
        snap = ref.get(transaction=txn)
        if not snap.exists:
            raise AuthError(409, "INCOMPLETE_SHOPPING_SOURCE", "Đợt mua của bữa không còn tồn tại.")
        batch = snap.to_dict()
        codes = {line["maNguyenLieu"] for line in meal["nguyenLieuKeHoach"]}
        if any(line["daMua"] and line["maNguyenLieu"] in codes for line in batch["nguyenLieuDot"]):
            raise AuthError(409, "MEAL_INGREDIENTS_PURCHASED", f"Bữa ăn thuộc đợt mua đã có nguyên liệu được đánh dấu Đã mua, không thể {action}.")
        return ref, batch

    @staticmethod
    def _sync_batch(txn, ref, batch, meals):
        if ref is None:
            return
        remaining = {line["maNguyenLieu"] for meal in meals if meal.get("maDotMua") == batch["maDotMua"] for line in meal["nguyenLieuKeHoach"]}
        existing = {row["maNguyenLieu"]: row for row in batch["nguyenLieuDot"]}
        if not remaining:
            if batch.get("tongThucChi") is not None:
                raise AuthError(409, "BATCH_ALREADY_PAID", "Đợt mua đã ghi nhận tổng thực chi.")
            if any(row["daMua"] for row in existing.values()):
                raise AuthError(409, "BATCH_HAS_PURCHASED_ITEMS", "Đợt mua đã có nguyên liệu đánh dấu Đã mua.")
            txn.delete(ref)
            return
        if any(row["daMua"] and code not in remaining for code, row in existing.items()):
            raise AuthError(409, "INGREDIENT_ALREADY_PURCHASED", "Nguyên liệu đã được đánh dấu Đã mua.")
        checklist = [existing.get(code, {"maNguyenLieu": code, "daMua": False, "daCoSan": False}) for code in sorted(remaining)]
        txn.update(ref, {"nguyenLieuDot": checklist})

    def remove_dish(self, account_id, meal_id, version_id):
        ref, _, _ = self._owned_meal(account_id, meal_id)

        @firestore.transactional
        def save(txn):
            menu, meal = self._read_meal(txn, ref, account_id, meal_id)
            DichVuThucDon.kiem_tra_tuan_chua_khoa(meal["ngayAn"])
            if meal.get("daNau"):
                raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu, không thể bỏ món.")
            batch_ref, batch = self._edit_batch(txn, meal, "bỏ món")
            versions = meal["monTrongBua"]
            if not any(link["maPhienBan"] == version_id for link in versions):
                raise AuthError(404, "MEAL_DISH_NOT_FOUND", "Không tìm thấy món ăn này trong bữa ăn.")
            if len(versions) <= 1:
                raise AuthError(409, "LAST_DISH_IN_MEAL", "Bữa ăn chỉ còn 1 món. Hãy chọn Không nấu nếu muốn bỏ cả bữa.")
            meal["monTrongBua"] = [link for link in versions if link["maPhienBan"] != version_id]
            meal["nguyenLieuKeHoach"] = [leaf for leaf in meal["nguyenLieuKeHoach"] if leaf["maPhienBan"] != version_id]
            self._sync_batch(txn, batch_ref, batch, menu["buaAn"])
            txn.update(ref, {"buaAn": menu["buaAn"]})

        save(self.client.transaction())
        return {"maBuaAn": meal_id, "maPhienBan": version_id, "removed": True}

    @staticmethod
    def _append_recipe(meal, template):
        version_id = template["maPhienBan"]
        multiplier = int(meal.get("heSoNauGop") or 1)
        meal["monTrongBua"].append({"maBuaAn": meal["maBuaAn"], "maPhienBan": version_id})
        for leaf in template["leaves"]:
            meal["nguyenLieuKeHoach"].append({"maBuaAn": meal["maBuaAn"], "maPhienBan": version_id,
                "maNguyenLieu": leaf["maNguyenLieu"], "tenNguyenLieuChot": leaf["tenNguyenLieuChot"],
                "kyHieuDonViChot": leaf["kyHieuDonViChot"], "soLuongChot": str(leaf["soLuongChot"] * multiplier),
                "thanhTienChot": str(leaf["thanhTienChot"] * multiplier)})

    def _trial(self, plan, meal, template, excluded, context, versions, outside):
        """Build the new meal snapshot and check the existing weekly/daily budget."""
        day = dt.date.fromisoformat(meal["ngayAn"])
        if meal["loaiBua"] not in template["meals"] or (DichVuHoSo.la_ngay_an_chay(context["profile"], day) and template["loaiChayMan"] != "CHAY"):
            raise AuthError(409, "DISH_NOT_ELIGIBLE", "Món ăn không phù hợp với bữa ăn này.")
        result = deepcopy(meal)
        result["monTrongBua"] = [link for link in result["monTrongBua"] if link["maPhienBan"] != excluded]
        result["nguyenLieuKeHoach"] = [leaf for leaf in result["nguyenLieuKeHoach"] if leaf["maPhienBan"] != excluded]
        other = [versions[str(link["maPhienBan"])] for link in result["monTrongBua"]]
        if any(row["maMon"] == template["maMon"] for row in other):
            raise AuthError(409, "DUPLICATE_DISH", "Món này đã có trong bữa ăn.")
        types = {row["loaiMon"] for row in other if not ComKem.la_mon_com(row["maMon"])}
        if template["loaiMon"] and template["loaiMon"] in types:
            raise AuthError(409, "DUPLICATE_DISH_TYPE", "Không thể chọn hai món cùng phân loại trong một bữa.")
        self._append_recipe(result, template)
        rice_ids = {row["maPhienBan"] for row in other if ComKem.la_mon_com(row["maMon"])}
        if (types | {template["loaiMon"]}) & STAPLE_TYPES:
            result["monTrongBua"] = [link for link in result["monTrongBua"] if link["maPhienBan"] not in rice_ids]
            result["nguyenLieuKeHoach"] = [leaf for leaf in result["nguyenLieuKeHoach"] if leaf["maPhienBan"] not in rice_ids]
        elif not rice_ids:
            by_dish = {tpl["maMon"]: vid for vid, tpl in context["riceTemplates"].items()}
            preferred = next((by_dish[row["maMon"]] for row in ComKem.danh_sach_ma() if row["maMon"] in by_dish), None)
            if preferred is not None:
                grams = next((Decimal(leaf["soLuongChot"]) / int(saved.get("heSoNauGop") or 1) for saved in plan["buaAn"] for leaf in saved["nguyenLieuKeHoach"] if ComKem.la_mon_com(versions.get(str(leaf["maPhienBan"]), {}).get("maMon"))), Decimal(250))
                rice = ComKem.thanh_phan(context, {"riceTins": str(grams / 250), "riceVersion": preferred, "versions": []})
                self._append_recipe(result, rice)
        week_start = plan["ngayBatDauTuan"]
        week_end = (dt.date.fromisoformat(week_start) + dt.timedelta(days=6)).isoformat()
        meals = [saved for saved in plan["buaAn"] if saved["maBuaAn"] != meal["maBuaAn"]] + [result]
        week_total = day_total = Decimal(0)
        for saved in meals:
            amount = sum((Decimal(leaf["thanhTienChot"]) for leaf in saved["nguyenLieuKeHoach"]), Decimal(0))
            week_total += amount
            if saved["ngayAn"] == meal["ngayAn"]:
                day_total += amount
        for row in outside:
            if week_start <= row["ngayAn"] <= week_end:
                amount = Decimal(row["chiPhi"])
                week_total += amount
                if row["ngayAn"] == meal["ngayAn"]:
                    day_total += amount
        budget = Decimal(plan["nganSachChot"])
        if day_total > Decimal(int(budget) // 7) or week_total > budget:
            raise AuthError(409, "DAILY_BUDGET_EXCEEDED", "Thực đơn vượt ngân sách ngày hoặc tuần.")
        return result

    def saved_dish_alternatives(self, account_id, meal_id, version_id):
        from backend.app.sinh_vien.lap_thuc_don.firestore_repository import (
            FirestorePlanningRepository,
        )

        _, plan, meal = self._owned_meal(account_id, meal_id)
        if meal.get("daNau"):
            raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu, không thể đổi món.")
        if not any(link["maPhienBan"] == version_id for link in meal["monTrongBua"]):
            raise AuthError(404, "MEAL_DISH_NOT_FOUND", "Không tìm thấy món ăn này trong bữa ăn.")
        context = FirestorePlanningRepository(self.client).context(account_id)
        versions = self._versions()
        outside = self._owned("outside_meals", account_id)
        existing = {versions[str(link["maPhienBan"])]["maMon"] for link in meal["monTrongBua"]}
        choices = []
        for template in context["templates"].values():
            if template["maMon"] in existing:
                continue
            try:
                self._trial(plan, meal, template, version_id, context, versions, outside)
            except AuthError:
                continue
            choices.append(template)
        old_cost = context["templates"].get(version_id, {}).get("cost", Decimal(0))
        choices.sort(key=lambda tpl: (abs(tpl["cost"] - old_cost), tpl["cost"], tpl["tenMon"]))
        multiplier = int(meal.get("heSoNauGop") or 1)
        return {"maBuaAn": meal_id, "maPhienBan": version_id, "heSoNauGop": multiplier,
                "items": [{key: tpl.get(key) for key in ("maPhienBan", "maMon", "tenMon", "loaiMon", "loaiChayMan", "duongDanAnh")} | {"cost": str(tpl["cost"] * multiplier)} for tpl in choices[:30]]}

    def swap_saved_dish(self, account_id, meal_id, version_id, replacement):
        from backend.app.sinh_vien.lap_thuc_don.firestore_repository import (
            FirestorePlanningRepository,
        )

        ref, _, _ = self._owned_meal(account_id, meal_id)
        context = FirestorePlanningRepository(self.client).context(account_id)
        versions = self._versions()

        @firestore.transactional
        def save(txn):
            plan, meal = self._read_meal(txn, ref, account_id, meal_id)
            DichVuThucDon.kiem_tra_tuan_chua_khoa(meal["ngayAn"])
            if meal.get("daNau"):
                raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu, không thể đổi món.")
            batch_ref, batch = self._edit_batch(txn, meal, "đổi món")
            if not any(link["maPhienBan"] == version_id for link in meal["monTrongBua"]):
                raise AuthError(404, "MEAL_DISH_NOT_FOUND", "Không tìm thấy món ăn này trong bữa ăn.")
            if replacement == version_id:
                return {"maBuaAn": meal_id, "maPhienBanMoi": version_id}
            template = context["templates"].get(replacement)
            if template is None:
                raise AuthError(409, "DISH_NOT_ELIGIBLE", "Món này không phù hợp hồ sơ.")
            outside = [snap.to_dict() for snap in self.client.collection("outside_meals").where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream(transaction=txn)]
            result = self._trial(plan, meal, template, version_id, context, versions, outside)
            updated = [result if saved["maBuaAn"] == meal_id else saved for saved in plan["buaAn"]]
            self._sync_batch(txn, batch_ref, batch, updated)
            txn.update(ref, {"buaAn": updated})
            return {"maBuaAn": meal_id, "maPhienBanCu": version_id, "maPhienBanMoi": replacement, "maMon": template["maMon"], "tenMon": template["tenMon"]}

        return save(self.client.transaction())

    @staticmethod
    def _slot(plan, date, kind, identity=0):
        return next((row for row in plan["buaAn"] if row["ngayAn"] == date and row["loaiBua"] == kind),
                    {"maBuaAn": identity, "maThucDon": plan["maThucDon"], "ngayAn": date, "loaiBua": kind,
                     "daNau": False, "maDotMua": None, "heSoNauGop": 1, "monTrongBua": [], "nguyenLieuKeHoach": []})

    def eligible_dishes(self, account_id, plan_id, date=None, kind=None):
        from backend.app.sinh_vien.lap_thuc_don.firestore_repository import (
            FirestorePlanningRepository,
        )

        plan = self.client.collection("menus").document(str(plan_id)).get().to_dict()
        if not plan or plan.get("maTaiKhoan") != account_id:
            raise AuthError(404, "PLAN_NOT_FOUND", "Không tìm thấy thực đơn.")
        context = FirestorePlanningRepository(self.client).context(account_id)
        versions = self._versions()
        outside = self._owned("outside_meals", account_id)
        choices = []
        for tpl in context["templates"].values():
            if kind and kind not in tpl["meals"]:
                continue
            if date and DichVuHoSo.la_ngay_an_chay(context["profile"], date) and tpl["loaiChayMan"] != "CHAY":
                continue
            if date and kind:
                meal = self._slot(plan, date.isoformat(), kind)
                try:
                    self._trial(plan, meal, tpl, None, context, versions, [row for row in outside if (row["ngayAn"], row["loaiBua"]) != (date.isoformat(), kind)])
                except AuthError:
                    continue
            choices.append(tpl)
        choices.sort(key=lambda tpl: (tpl["cost"], tpl["tenMon"]))
        return {"maThucDon": plan_id, "items": [{key: tpl.get(key) for key in ("maPhienBan", "maMon", "tenMon", "loaiMon", "loaiChayMan", "duongDanAnh")} | {"cost": str(tpl["cost"])} for tpl in choices[:40]]}

    def add_dish(self, account_id, plan_id, date, kind, version_id):
        from backend.app.sinh_vien.lap_thuc_don.firestore_repository import (
            FirestorePlanningRepository,
        )

        context = FirestorePlanningRepository(self.client).context(account_id)
        template = context["templates"].get(version_id)
        if template is None:
            raise AuthError(409, "DISH_NOT_ELIGIBLE", "Món này không phù hợp hồ sơ.")
        versions = self._versions()
        collection = self.client.collection("menus")
        ref = collection.document(str(plan_id))
        sequence = self.client.collection("migration_meta").document("planning_sequence")
        initial = max((meal["maBuaAn"] for row in collection.stream() for meal in row.to_dict()["buaAn"]), default=0) + 1
        day = date.isoformat()

        @firestore.transactional
        def save(txn):
            plan = ref.get(transaction=txn).to_dict()
            if not plan or plan.get("maTaiKhoan") != account_id:
                raise AuthError(404, "PLAN_NOT_FOUND", "Không tìm thấy thực đơn.")
            start = dt.date.fromisoformat(plan["ngayBatDauTuan"])
            DichVuThucDon.kiem_tra_tuan_chua_khoa(start)
            if not start <= date <= start + dt.timedelta(days=6):
                raise AuthError(422, "DATE_OUT_OF_PLAN", "Ngày không nằm trong tuần của thực đơn.")
            counter = sequence.get(transaction=txn)
            counters = counter.to_dict() if counter.exists else {}
            meal_id = max(initial, counters.get("next_meal", 1))
            meal = self._slot(plan, day, kind, meal_id)
            if meal.get("daNau"):
                raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu.")
            batch_ref, batch = self._edit_batch(txn, meal, "thêm món")
            outside_snapshots = list(self.client.collection("outside_meals").where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream(transaction=txn))
            reused_snapshots = list(self.client.collection("reused_meals").where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream(transaction=txn))
            outside = [snap.to_dict() for snap in outside_snapshots if (snap.to_dict()["ngayAn"], snap.to_dict()["loaiBua"]) != (day, kind)]
            result = self._trial(plan, meal, template, None, context, versions, outside)
            updated = [saved for saved in plan["buaAn"] if saved["maBuaAn"] != meal["maBuaAn"]] + [result]
            self._sync_batch(txn, batch_ref, batch, updated)
            for snap in outside_snapshots + reused_snapshots:
                row = snap.to_dict()
                if (row["ngayAn"], row["loaiBua"]) == (day, kind):
                    txn.delete(snap.reference)
            txn.update(ref, {"buaAn": updated})
            if meal["maBuaAn"] == meal_id:
                txn.set(sequence, counters | {"next_meal": meal_id + 1})
            return {"maBuaAn": meal["maBuaAn"], "maPhienBan": version_id, "maMon": template["maMon"], "tenMon": template["tenMon"]}

        return save(self.client.transaction())

    def batch_dinner(self, account_id, meal_id, multiplier, previous):
        if not 1 <= multiplier <= 4 or not 1 <= previous <= 4:
            raise AuthError(422, "INVALID_MULTIPLIER", "Hệ số nấu gộp phải từ 1 đến 4 bữa.")
        ref, _, _ = self._owned_meal(account_id, meal_id)
        reused_collection = self.client.collection("reused_meals")
        sequence = self.client.collection("migration_meta").document("reused_sequence")
        initial = max((snap.to_dict()["maBuaDungLai"] for snap in reused_collection.stream()), default=0) + 1

        @firestore.transactional
        def save(txn):
            plan, meal = self._read_meal(txn, ref, account_id, meal_id)
            date = dt.date.fromisoformat(meal["ngayAn"])
            DichVuThucDon.kiem_tra_tuan_chua_khoa(date)
            if meal["loaiBua"] == "SANG" and multiplier > 3:
                raise AuthError(422, "INVALID_MULTIPLIER", "Bữa sáng chỉ hỗ trợ tối đa 3 bữa.")
            targets = list(DichVuThucDon._cac_bua_chinh_tiep_theo(date, meal["loaiBua"], multiplier - 1))
            slots = {(day.isoformat(), kind) for day, kind in targets}
            result = {"maBuaAn": meal_id, "multiplier": multiplier, "date": date.isoformat(), "loaiBua": meal["loaiBua"], "targets": [{"date": day.isoformat(), "loaiBua": kind} for day, kind in targets]}
            stored = int(meal.get("heSoNauGop") or 1)
            if stored == multiplier:
                return result
            if stored != previous:
                raise AuthError(409, "STALE_MEAL", "Bữa nấu gộp đã thay đổi. Vui lòng tải lại thực đơn.")
            if meal.get("daNau"):
                raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu.")
            outside = [snap.to_dict() for snap in self.client.collection("outside_meals").where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream(transaction=txn)]
            reused = list(reused_collection.where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream(transaction=txn))
            owned = [snap.to_dict() for snap in self.client.collection("menus").where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream(transaction=txn)]
            counter = sequence.get(transaction=txn)
            if any((row["ngayAn"], row["loaiBua"]) in slots for row in outside) or any((snap.to_dict()["ngayAn"], snap.to_dict()["loaiBua"]) in slots and snap.to_dict()["maBuaAnNguon"] != meal_id for snap in reused):
                raise AuthError(409, "MEAL_MODE_CONFLICT", "Bữa đích đã ghi ăn ngoài hoặc dùng lại từ bữa khác.")
            affected = [row for row in plan["buaAn"] if (row["ngayAn"], row["loaiBua"]) in slots]
            if any((row["ngayAn"], row["loaiBua"]) in slots for other in owned if other["maThucDon"] != plan["maThucDon"] for row in other["buaAn"]):
                raise AuthError(409, "MEAL_MODE_CONFLICT", "Bữa đích thuộc thực đơn tuần khác.")
            batches = {}
            for row in [meal, *affected]:
                if row.get("daNau"):
                    raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa đích đã hoàn thành nấu.")
                if row is not meal and any(snap.to_dict()["maBuaAnNguon"] == row["maBuaAn"] for snap in reused):
                    raise AuthError(409, "MEAL_MODE_CONFLICT", "Bữa đích đang là nguồn nấu gộp.")
                batch_ref, batch = self._edit_batch(txn, row, "nấu gộp")
                if batch_ref is not None:
                    batches[batch["maDotMua"]] = (batch_ref, batch)
            factor = Decimal(multiplier) / Decimal(stored)
            for leaf in meal["nguyenLieuKeHoach"]:
                leaf["soLuongChot"] = str(max(Decimal(".001"), (Decimal(leaf["soLuongChot"]) * factor).quantize(Decimal(".001"))))
                leaf["thanhTienChot"] = str((Decimal(leaf["thanhTienChot"]) * factor).quantize(Decimal("1")))
            meal["heSoNauGop"] = multiplier
            removed = {row["maBuaAn"] for row in affected}
            updated = [row for row in plan["buaAn"] if row["maBuaAn"] not in removed]
            budget = Decimal(plan["nganSachChot"])
            end = (dt.date.fromisoformat(plan["ngayBatDauTuan"]) + dt.timedelta(days=6)).isoformat()
            costs = [(row["ngayAn"], sum((Decimal(leaf["thanhTienChot"]) for leaf in row["nguyenLieuKeHoach"]), Decimal(0))) for row in updated]
            costs += [(row["ngayAn"], Decimal(row["chiPhi"])) for row in outside if plan["ngayBatDauTuan"] <= row["ngayAn"] <= end]
            if sum(amount for _, amount in costs) > budget or sum(amount for day, amount in costs if day == date.isoformat()) > int(budget) // 7:
                raise AuthError(409, "DAILY_BUDGET_EXCEEDED", "Thực đơn vượt ngân sách ngày hoặc tuần.")
            next_id = max(initial, counter.to_dict().get("next_id", 1) if counter.exists else 1)
            for snap in reused:
                if snap.to_dict()["maBuaAnNguon"] == meal_id:
                    txn.delete(snap.reference)
            for index, (day, kind) in enumerate(targets):
                identity = next_id + index
                txn.create(reused_collection.document(str(identity)), {"maBuaDungLai": identity, "maTaiKhoan": account_id, "maBuaAnNguon": meal_id, "ngayAn": day.isoformat(), "loaiBua": kind})
            txn.set(sequence, {"next_id": next_id + len(targets)})
            for batch_ref, batch in batches.values():
                self._sync_batch(txn, batch_ref, batch, updated)
            txn.update(ref, {"buaAn": updated})
            return result

        return save(self.client.transaction())

    def replace_pantry(self, account_id, meal_id, dish_id, available):
        from backend.app.sinh_vien.lap_thuc_don.firestore_repository import (
            FirestorePlanningRepository,
        )

        ref, _, _ = self._owned_meal(account_id, meal_id)
        context = FirestorePlanningRepository(self.client).context(account_id)
        template = next((tpl for tpl in context["templates"].values() if tpl["maMon"] == dish_id), None)
        if template is None:
            raise AuthError(409, "DISH_NOT_ELIGIBLE", "Món này không phù hợp hồ sơ.")

        @firestore.transactional
        def save(txn):
            plan, meal = self._read_meal(txn, ref, account_id, meal_id)
            DichVuThucDon.kiem_tra_tuan_chua_khoa(meal["ngayAn"])
            batch_ref, batch = self._edit_batch(txn, meal, "đổi món")
            reused = list(self.client.collection("reused_meals").where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream(transaction=txn))
            outside = [snap.to_dict() for snap in self.client.collection("outside_meals").where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream(transaction=txn)]
            result = deepcopy(meal)
            result.update(monTrongBua=[], nguyenLieuKeHoach=[])
            multiplier = result.get("heSoNauGop")
            result["heSoNauGop"] = 1
            self._append_recipe(result, template)
            result["heSoNauGop"] = multiplier
            updated = [result if row["maBuaAn"] == meal_id else row for row in plan["buaAn"]]
            start = plan["ngayBatDauTuan"]
            end = (dt.date.fromisoformat(start) + dt.timedelta(days=6)).isoformat()
            costs = [(row["ngayAn"], sum((Decimal(leaf["thanhTienChot"]) for leaf in row["nguyenLieuKeHoach"]), Decimal(0))) for row in updated]
            costs += [(row["ngayAn"], Decimal(row["chiPhi"])) for row in outside if start <= row["ngayAn"] <= end]
            budget = Decimal(plan["nganSachChot"])
            if sum(amount for _, amount in costs) > budget or sum(amount for day, amount in costs if day == meal["ngayAn"]) > int(budget) // 7:
                raise AuthError(409, "DAILY_BUDGET_EXCEEDED", "Thực đơn vượt ngân sách ngày hoặc tuần.")
            for snap in reused:
                if snap.to_dict()["maBuaAnNguon"] == meal_id:
                    txn.delete(snap.reference)
            if batch is not None:
                remaining = {leaf["maNguyenLieu"]: leaf["tenNguyenLieuChot"].lower() for row in updated if row.get("maDotMua") == batch["maDotMua"] for leaf in row["nguyenLieuKeHoach"]}
                keywords = [value.strip().lower() for value in available if value and value.strip()]
                items = {line["maNguyenLieu"]: dict(line) for line in batch["nguyenLieuDot"]}
                for code, name in remaining.items():
                    if any(key in name for key in keywords):
                        line = items.setdefault(code, {"maNguyenLieu": code, "daMua": False, "daCoSan": False})
                        if not line["daMua"]:
                            line["daCoSan"] = True
                batch["nguyenLieuDot"] = list(items.values())
            self._sync_batch(txn, batch_ref, batch, updated)
            txn.update(ref, {"buaAn": updated})
            return {"maBuaAn": meal_id, "maMon": dish_id, "tenMon": template["tenMon"]}

        return save(self.client.transaction())

    def skip_meal(self, account_id: int, meal_id: int):
        meal_ref, _, _ = self._owned_meal(account_id, meal_id)

        @firestore.transactional
        def save(txn):
            menu, meal = self._read_meal(txn, meal_ref, account_id, meal_id)
            DichVuThucDon.kiem_tra_tuan_chua_khoa(meal["ngayAn"])
            if meal.get("daNau"):
                raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu, không thể hủy.")
            batch_ref, batch = self._edit_batch(txn, meal, "hủy bữa")
            updated = [row for row in menu["buaAn"] if row["maBuaAn"] != meal_id]
            self._sync_batch(txn, batch_ref, batch, updated)
            txn.update(meal_ref, {"buaAn": updated})
            return meal

        meal = save(self.client.transaction())
        return {"maBuaAn": meal_id, "skipped": True,
                "date": str(meal["ngayAn"]), "loaiBua": meal["loaiBua"]}

    def upsert_eat_out(self, account_id: int, date, meal_type, cost, note, confirm_over_budget=True):
        day = date if isinstance(date, dt.date) else dt.date.fromisoformat(date)
        DichVuThucDon.kiem_tra_tuan_chua_khoa(day)
        date = day.isoformat()
        cost = Decimal(str(cost))
        monday = DichVuThucDon.dau_tuan(day).isoformat()
        sunday = (dt.date.fromisoformat(monday) + dt.timedelta(days=6)).isoformat()
        collection = self.client.collection("outside_meals")
        sequence = self.client.collection("migration_meta").document("planning_sequence")
        initial = max((row.to_dict()["maBuaAnNgoai"] for row in collection.stream()), default=0) + 1

        @firestore.transactional
        def save(txn):
            counter = sequence.get(transaction=txn)
            rows = [row.to_dict() for row in collection.where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream(transaction=txn)]
            plans = [row.to_dict() for row in self.client.collection("menus").where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream(transaction=txn)]
            profile = self.client.collection("profiles").document(str(account_id)).get(transaction=txn).to_dict() or {}
            existing = next((row for row in rows if row["ngayAn"] == date and row["loaiBua"] == meal_type), None)
            if not confirm_over_budget and cost > 0:
                plan = next((row for row in plans if row["ngayBatDauTuan"] == monday), None)
                budget = plan["nganSachChot"] if plan else profile.get("nganSachTuan")
                if budget is not None:
                    week_total = day_total = cost
                    for row in rows:
                        if monday <= row["ngayAn"] <= sunday and row is not existing:
                            amount = Decimal(row["chiPhi"])
                            week_total += amount
                            if row["ngayAn"] == date:
                                day_total += amount
                    for meal in (plan or {}).get("buaAn", []):
                        amount = sum((Decimal(leaf["thanhTienChot"]) for leaf in meal["nguyenLieuKeHoach"]), Decimal(0))
                        week_total += amount
                        if meal["ngayAn"] == date:
                            day_total += amount
                    if week_total > Decimal(budget) or day_total > Decimal(int(Decimal(budget)) // 7):
                        raise AuthError(409, "EATOUT_BUDGET_EXCEEDED", "Khoản ăn ngoài này vượt ngân sách ngày hoặc tuần.")
            counters = counter.to_dict() if counter.exists else {}
            key = existing["maBuaAnNgoai"] if existing else max(initial, counters.get("next_outside", 1))
            ref = collection.document(str(key))
            payload = {"maBuaAnNgoai": key, "maTaiKhoan": account_id, "ngayAn": date,
                       "loaiBua": meal_type, "chiPhi": str(cost), "ghiChu": note}
            if existing:
                txn.set(ref, payload)
            else:
                txn.create(ref, payload)
                txn.set(sequence, counters | {"next_outside": key + 1})

        save(self.client.transaction())
        return {"ngayAn": date, "loaiBua": meal_type, "chiPhi": str(cost)}

    def delete_eat_out(self, account_id: int, date, meal_type):
        date = date.isoformat() if isinstance(date, dt.date) else str(date)
        DichVuThucDon.kiem_tra_tuan_chua_khoa(date)
        rows = self._owned("outside_meals", account_id)
        existing = next((row for row in rows if row["ngayAn"] == date and row["loaiBua"] == meal_type), None)
        if existing is not None:
            self.client.collection("outside_meals").document(str(existing["maBuaAnNgoai"])).delete()
        return {"ngayAn": date, "loaiBua": meal_type, "deleted": True}

    def _public_versions(self):
        return {version["maPhienBan"]: version for snap in self.client.collection("dishes").stream()
                for dish in [snap.to_dict()] if dish.get("trangThai") == "CONG_KHAI"
                for version in dish.get("phienBan", [])}

    def community_list(self, goal=None):
        records = [snap.to_dict() for snap in self.client.collection("legacy_ThucDonCongDong").stream()]
        records = sorted((row for row in records if goal is None or row.get("mucTieu") == goal),
                         key=lambda row: (row["luotApDung"], row["maMau"]), reverse=True)[:40]
        versions = self._public_versions()
        items = []
        for row in records:
            plan = self.client.collection("menus").document(str(row["maThucDonGoc"])).get().to_dict() or {}
            owner = self.client.collection("accounts").document(str(row["maTaiKhoan"])).get().to_dict() or {}
            names = list(dict.fromkeys(versions[link["maPhienBan"]]["tenMon"] for meal in plan.get("buaAn", [])
                         for link in meal.get("monTrongBua", []) if link["maPhienBan"] in versions))[:5]
            items.append({key: row.get(key) for key in ("maMau", "tieuDe", "moTa", "mucTieu", "soBuaNau", "luotApDung")}
                         | {"tongDuToan": str(row["tongDuToan"]), "ngayTao": str(row["ngayTao"]), "tacGia": owner.get("hoTen"), "previewDishes": names})
        return {"items": items}

    def share_community(self, account_id, plan_id, title, description, goal):
        title = title.strip()
        if not title:
            raise AuthError(422, "INVALID_TITLE", "Vui lòng nhập tiêu đề cho thực đơn mẫu.")
        collection = self.client.collection("legacy_ThucDonCongDong")
        sequence = self.client.collection("migration_meta").document("community_sequence")
        initial = max((row.to_dict()["maMau"] for row in collection.stream()), default=0) + 1
        public = self._public_versions()

        @firestore.transactional
        def save(txn):
            snap = self.client.collection("menus").document(str(plan_id)).get(transaction=txn)
            plan = snap.to_dict() if snap.exists else None
            counter = sequence.get(transaction=txn)
            if not plan or plan["maTaiKhoan"] != account_id:
                raise AuthError(404, "PLAN_NOT_FOUND", "Không tìm thấy thực đơn của bạn để chia sẻ.")
            meals = plan.get("buaAn", [])
            if not meals:
                raise AuthError(409, "EMPTY_PLAN", "Thực đơn chưa có bữa nấu nào để chia sẻ.")
            if any(link["maPhienBan"] not in public for meal in meals for link in meal["monTrongBua"]):
                raise AuthError(409, "PRIVATE_DISH_NOT_SHAREABLE", "Không thể chia sẻ thực đơn có món riêng tư hoặc ngừng phục vụ.")
            total = sum((Decimal(leaf["thanhTienChot"]) for meal in meals for leaf in meal["nguyenLieuKeHoach"]), Decimal(0))
            identity = max(initial, counter.to_dict().get("next_id", 1) if counter.exists else 1)
            txn.create(collection.document(legacy_document_id(identity)), {"maMau": identity, "maTaiKhoan": account_id, "maThucDonGoc": plan_id,
                       "tieuDe": title, "moTa": (description or "").strip() or None, "mucTieu": goal, "tongDuToan": str(total),
                       "soBuaNau": len(meals), "luotApDung": 0, "ngayTao": dt.datetime.now(dt.timezone.utc).isoformat()})
            txn.set(sequence, {"next_id": identity + 1})
            return {"maMau": identity, "tieuDe": title, "tongDuToan": str(total), "soBuaNau": len(meals), "message": "Đã chia sẻ thực đơn tuần mẫu tới cộng đồng Comi!"}

        return save(self.client.transaction())

    def copy_week(self, account_id, target, source_start=None, template_id=None):
        target = DichVuThucDon.dau_tuan(target)
        DichVuThucDon.kiem_tra_tuan_chua_khoa(target)
        if source_start is not None and DichVuThucDon.dau_tuan(source_start) == target:
            raise AuthError(422, "SAME_WEEK", "Tuần nguồn và tuần đích phải khác nhau.")
        collection = self.client.collection("menus")
        all_plans = [snap.to_dict() for snap in collection.stream()]
        first_plan = max((row["maThucDon"] for row in all_plans), default=0) + 1
        first_meal = max((meal["maBuaAn"] for row in all_plans for meal in row["buaAn"]), default=0) + 1
        sequence = self.client.collection("migration_meta").document("planning_sequence")
        public = self._public_versions() if template_id is not None else {}

        @firestore.transactional
        def save(txn):
            counter = sequence.get(transaction=txn)
            owned = [snap.to_dict() for snap in collection.where(filter=FieldFilter("maTaiKhoan", "==", account_id)).stream(transaction=txn)]
            profile = self.client.collection("profiles").document(str(account_id)).get(transaction=txn).to_dict() or {}
            template = None
            if template_id is not None:
                template_ref = self.client.collection("legacy_ThucDonCongDong").document(legacy_document_id(template_id))
                snap = template_ref.get(transaction=txn)
                if not snap.exists:
                    raise AuthError(404, "TEMPLATE_NOT_FOUND", "Không tìm thấy thực đơn cộng đồng này.")
                template = snap.to_dict()
                source = collection.document(str(template["maThucDonGoc"])).get(transaction=txn).to_dict()
                if not source:
                    raise AuthError(404, "SOURCE_PLAN_MISSING", "Thực đơn gốc không còn tồn tại.")
                source_profile = self.client.collection("profiles").document(str(source["maTaiKhoan"])).get(transaction=txn).to_dict() or {}
            else:
                source = next((row for row in owned if row["ngayBatDauTuan"] == DichVuThucDon.dau_tuan(source_start).isoformat()), None)
                if not source:
                    raise AuthError(404, "SOURCE_PLAN_NOT_FOUND", "Không tìm thấy thực đơn ở tuần nguồn để sao chép.")
                source_profile = profile
            if any(row["ngayBatDauTuan"] == target.isoformat() for row in owned):
                raise AuthError(409, "TARGET_PLAN_EXISTS", "Tuần đích đã có thực đơn.")
            counters = counter.to_dict() if counter.exists else {}
            plan_id = max(first_plan, counters.get("next_plan", 1))
            next_meal = max(first_meal, counters.get("next_meal", 1))
            ratio = Decimal(profile.get("soNguoiAn") or 1) / Decimal(source_profile.get("soNguoiAn") or 1)
            allergies = {row["maNguyenLieu"] for row in profile.get("diUng", [])}
            offset = target - dt.date.fromisoformat(source["ngayBatDauTuan"])
            meals = deepcopy(source["buaAn"])
            for position, meal in enumerate(meals):
                if template is not None:
                    for link in meal["monTrongBua"]:
                        version = public.get(link["maPhienBan"])
                        if not version:
                            raise AuthError(409, "PRIVATE_DISH_NOT_SHAREABLE", "Thực đơn mẫu có món riêng tư hoặc đã ngừng phục vụ.")
                        if profile.get("cheDoAn") == "CHAY_TRUONG" and version["loaiChayMan"] != "CHAY":
                            raise AuthError(409, "COMMUNITY_MENU_DIET_CONFLICT", "Thực đơn mẫu không phù hợp chế độ ăn chay trường.")
                    if any(leaf["maNguyenLieu"] in allergies for leaf in meal["nguyenLieuKeHoach"]):
                        raise AuthError(409, "COMMUNITY_MENU_ALLERGY_CONFLICT", "Thực đơn mẫu chứa nguyên liệu bạn bị dị ứng.")
                meal.update(maThucDon=plan_id, maBuaAn=next_meal + position, ngayAn=(dt.date.fromisoformat(meal["ngayAn"]) + offset).isoformat(), daNau=False, maDotMua=None)
                for line in meal["monTrongBua"] + meal["nguyenLieuKeHoach"]:
                    line["maBuaAn"] = meal["maBuaAn"]
                if template is not None and ratio != 1:
                    for leaf in meal["nguyenLieuKeHoach"]:
                        leaf["soLuongChot"] = str((Decimal(leaf["soLuongChot"]) * ratio).quantize(Decimal(".001"), rounding=ROUND_HALF_UP))
                        leaf["thanhTienChot"] = str((Decimal(leaf["thanhTienChot"]) * ratio).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            txn.create(collection.document(str(plan_id)), {"maThucDon": plan_id, "maTaiKhoan": account_id, "ngayBatDauTuan": target.isoformat(),
                       "nganSachChot": str(profile.get("nganSachTuan") or source["nganSachChot"]), "buaAn": meals})
            txn.set(sequence, counters | {"next_plan": plan_id + 1, "next_meal": next_meal + len(meals)})
            if template is not None:
                txn.update(template_ref, {"luotApDung": template["luotApDung"] + 1})
            return {"maThucDon": plan_id, "weekStart": target.isoformat(), "copiedMeals": len(meals),
                    "message": f"Đã sao chép {len(meals)} bữa ăn sang tuần {target.isoformat()}!"}

        return save(self.client.transaction())

    def week(self, account_id: int, start: dt.date):
        profile = FirestoreProfileRepository(self.client).read(account_id)
        end = start + dt.timedelta(days=6)
        days = []
        for offset in range(7):
            date = start + dt.timedelta(days=offset)
            day_diet = None
            if profile.get("cheDoAn"):
                try:
                    day_diet = "CHAY" if DichVuHoSo.la_ngay_an_chay(profile, date) else "MAN"
                except AuthError:
                    day_diet = None
            days.append({
                "date": date.isoformat(),
                "dayDiet": day_diet,
                "meals": [],
                "nutrition": {"calo": 0, "dam": 0.0, "tinhBot": 0.0, "chatBeo": 0.0},
            })
        outside = [
            row for row in self._owned("outside_meals", account_id)
            if start.isoformat() <= row["ngayAn"] <= end.isoformat()
        ]
        outside.sort(key=lambda row: row["maBuaAnNgoai"])
        eat_out = [{
            "ngayAn": str(row["ngayAn"]),
            "loaiBua": row["loaiBua"],
            "chiPhi": str(row["chiPhi"]),
            "ghiChu": row["ghiChu"],
        } for row in outside]
        result = {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "mucTieuCaloNgay": profile.get("mucTieuCaloNgay"),
            "plan": None,
            "days": days,
            "eatOutMeals": eat_out,
            "reusedMeals": [],
        }
        owned_menus = self._owned("menus", account_id)
        plans = [row for row in owned_menus if row["ngayBatDauTuan"] == start.isoformat()]
        if not plans:
            return result
        if len(plans) != 1:
            raise RuntimeError("Multiple saved menus for one account and week")
        plan = plans[0]
        versions = self._versions()
        meals = sorted(plan["buaAn"], key=lambda row: (row["ngayAn"], row["maBuaAn"]))
        batch_ids = {meal["maDotMua"] for meal in meals if meal.get("maDotMua") is not None}
        batches = {}
        for batch_id in batch_ids:
            snapshot = self.client.collection("shopping_batches").document(str(batch_id)).get()
            if snapshot.exists:
                batches[batch_id] = snapshot.to_dict()
        total = Decimal(0)
        for meal in meals:
            dishes = []
            snapshots = meal["nguyenLieuKeHoach"]
            purchased = False
            batch_id = meal.get("maDotMua")
            if batch_id in batches:
                bought = {
                    line["maNguyenLieu"] for line in batches[batch_id]["nguyenLieuDot"]
                    if line["daMua"]
                }
                purchased = bool(bought & {row["maNguyenLieu"] for row in snapshots})
            for link in sorted(meal["monTrongBua"], key=lambda row: row["maPhienBan"]):
                version_id = link["maPhienBan"]
                version = versions.get(str(version_id))
                if version is None:
                    raise AuthError(
                        409, "INCOMPLETE_PLAN_SNAPSHOT", "Thực đơn đã lưu thiếu dữ liệu dự toán. Vui lòng liên hệ quản trị viên."
                    )
                leaves = [row for row in snapshots if row["maPhienBan"] == version_id]
                if not leaves:
                    raise AuthError(
                        409, "INCOMPLETE_PLAN_SNAPSHOT", "Thực đơn đã lưu thiếu dữ liệu dự toán. Vui lòng liên hệ quản trị viên."
                    )
                cost = sum((Decimal(row["thanhTienChot"]) for row in leaves), Decimal(0))
                total += cost
                rice = ComKem.la_mon_com(version["maMon"])
                rice_amount = None
                if rice:
                    grams = Decimal(str(leaves[0]["soLuongChot"]))
                    rice_amount = {
                        "grams": format(grams.normalize(), "f"),
                        "tins": format((grams / 250).normalize(), "f"),
                    }
                dishes.append({
                    "maPhienBan": version_id,
                    "maMon": version["maMon"],
                    "tenMon": f"Cơm trắng ({rice_amount['tins']} lon)" if rice else version["tenMon"],
                    "loaiChayMan": version["loaiChayMan"],
                    "loaiMon": version["loaiMon"],
                    "duongDanAnh": version["duongDanAnh"],
                    "calo": version["calo"],
                    "dam": float(version["dam"]) if version["dam"] is not None else None,
                    "tinhBot": float(version["tinhBot"]) if version["tinhBot"] is not None else None,
                    "chatBeo": float(version["chatBeo"]) if version["chatBeo"] is not None else None,
                    "chiPhiChot": str(cost),
                    "isRice": rice,
                    "rice": rice_amount,
                })
            position = (dt.date.fromisoformat(meal["ngayAn"]) - start).days
            if not 0 <= position < 7:
                raise AuthError(409, "PLAN_DATE_MISMATCH", "Thực đơn đã lưu có ngày không thuộc tuần.")
            if not dishes:
                raise AuthError(409, "INCOMPLETE_PLAN_SNAPSHOT", "Bữa đã lưu thiếu món ăn.")
            nutrition = days[position]["nutrition"]
            for item in dishes:
                nutrition["calo"] += int(item["calo"] or 0)
                for field in ("dam", "tinhBot", "chatBeo"):
                    nutrition[field] = round(nutrition[field] + float(item[field] or 0), 1)
            days[position]["meals"].append({
                "maBuaAn": meal["maBuaAn"],
                "loaiBua": meal["loaiBua"],
                "daNau": meal["daNau"],
                "daMuaNguyenLieu": purchased,
                "heSoNauGop": meal.get("heSoNauGop", 1),
                "dishes": dishes,
            })
        if not meals:
            raise AuthError(409, "INCOMPLETE_PLAN_SNAPSHOT", "Thực đơn đã lưu thiếu bữa ăn.")
        budget = Decimal(plan["nganSachChot"])
        result["plan"] = {
            "maThucDon": plan["maThucDon"],
            "nganSachChot": str(plan["nganSachChot"]),
            "tongDuToan": str(total),
            "chenhLech": str(budget - total),
        }
        all_meals = {
            meal["maBuaAn"]: meal
            for saved in owned_menus for meal in saved["buaAn"]
        }
        reused = [
            row for row in self._owned("reused_meals", account_id)
            if start.isoformat() <= row["ngayAn"] <= end.isoformat()
            and row["maBuaAnNguon"] in all_meals
        ]
        reused.sort(key=lambda row: row["maBuaDungLai"])
        result["reusedMeals"] = [{
            "ngayAn": str(row["ngayAn"]),
            "loaiBua": row["loaiBua"],
            "maBuaAnNguon": row["maBuaAnNguon"],
            "sourceDate": str(all_meals[row["maBuaAnNguon"]]["ngayAn"]),
            "sourceKind": all_meals[row["maBuaAnNguon"]]["loaiBua"],
        } for row in reused]
        return result
