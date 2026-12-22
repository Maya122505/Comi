"""Firestore statistics and living-expense reads/writes."""
# ruff: noqa: E701, E702, E501

import calendar
import datetime as dt
from decimal import Decimal

from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.firebase import legacy_document_id
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.sinh_vien.di_cho.firestore_repository import FirestoreShoppingRepository
from backend.app.sinh_vien.thong_ke.dich_vu import DichVuThongKe
from backend.app.sinh_vien.thuc_don.firestore_repository import FirestoreMenuRepository


class FirestoreStatisticsRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)

    def _outside(self, account_id, start, end):
        return [
            row.to_dict()
            for row in self.client.collection("outside_meals")
            .where(filter=FieldFilter("maTaiKhoan", "==", account_id))
            .stream()
            if start <= row.to_dict()["ngayAn"] <= end
        ]

    def week(self, account_id, start):
        end = start + dt.timedelta(days=6)
        menu = FirestoreMenuRepository(self.client).week(account_id, start)
        shopping = FirestoreShoppingRepository(self.client).week(account_id, start)
        outside = self._outside(account_id, start.isoformat(), end.isoformat())
        outside_total = sum((Decimal(row["chiPhi"]) for row in outside), Decimal(0))
        plan = menu["plan"]
        batches = shopping["batches"]
        if plan:
            batch_rows = {snapshot.to_dict()["maDotMua"]: snapshot.to_dict() for snapshot in self.client.collection("shopping_batches").where(filter=FieldFilter("maThucDon", "==", plan["maThucDon"])).stream()}
            batches = [row | {"ngayMuaThucTe": batch_rows[row["maDotMua"]].get("ngayMuaThucTe")} for row in batches]
            batches.sort(key=lambda row: (row.get("ngayMuaThucTe") or "", row["maDotMua"]))
        actual = DichVuThongKe.tong_da_ghi(batches)
        return {
            "mode": "week",
            "start": start.isoformat(),
            "end": end.isoformat(),
            "plan": menu["plan"],
            "batches": batches,
            "eatOutMeals": [
                {
                    "ngayAn": row["ngayAn"],
                    "loaiBua": row["loaiBua"],
                    "chiPhi": str(row["chiPhi"]),
                    "ghiChu": row.get("ghiChu"),
                }
                for row in outside
            ],
            "cookedMeals": sum(len(day["meals"]) for day in menu["days"]),
            "tongThucChi": DichVuThongKe.chuoi_tien(actual),
            "tongAnNgoai": str(outside_total),
            "chenhLech": DichVuThongKe.chuoi_tien(DichVuThongKe.ngan_sach_con_lai(plan["nganSachChot"], actual, outside_total)) if plan else None,
            "recordedBatches": sum(row["tongThucChi"] is not None for row in shopping["batches"]),
            "totalBatches": len(shopping["batches"]),
            "unallocatedMeals": len(shopping["unallocatedMeals"]),
        }

    def month(self, account_id, month=None):
        month = month or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m")
        try:
            first = dt.date.fromisoformat(month + "-01")
            if first.strftime("%Y-%m") != month:
                raise ValueError
        except ValueError:
            raise AuthError(422, "INVALID_MONTH", "Tháng phải có dạng YYYY-MM hợp lệ.") from None
        last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
        plans = {
            row["maThucDon"]: row
            for snapshot in self.client.collection("menus")
            .where(filter=FieldFilter("maTaiKhoan", "==", account_id))
            .stream()
            for row in [snapshot.to_dict()]
        }
        rows = [snapshot.to_dict() for plan_id in plans for snapshot in self.client.collection("shopping_batches").where(filter=FieldFilter("maThucDon", "==", plan_id)).stream()]
        batches = []
        days = {}
        for row in rows:
            plan = plans.get(row["maThucDon"])
            if (
                not plan
                or row.get("ngayMuaThucTe") is None
                or not first.isoformat() <= row["ngayMuaThucTe"] <= last.isoformat()
            ):
                continue
            amount = row.get("tongThucChi")
            if amount is None:
                continue
            estimate = sum(
                (
                    Decimal(leaf["thanhTienChot"])
                    for meal in plan["buaAn"]
                    if meal.get("maDotMua") == row["maDotMua"]
                    for leaf in meal["nguyenLieuKeHoach"]
                ),
                Decimal(0),
            )
            batches.append(
                {
                    "maDotMua": row["maDotMua"],
                    "tenDot": row["tenDot"],
                    "ngayMuaThucTe": row["ngayMuaThucTe"],
                    "tongDuToan": str(estimate),
                    "tongThucChi": str(amount),
                }
            )
            days[row["ngayMuaThucTe"]] = days.get(row["ngayMuaThucTe"], Decimal(0)) + Decimal(
                amount
            )
        outside = self._outside(account_id, first.isoformat(), last.isoformat())
        outside_total = sum((Decimal(row["chiPhi"]) for row in outside), Decimal(0))
        total = (
            sum((Decimal(row["tongThucChi"]) for row in batches), Decimal(0)) if batches else None
        )
        return {
            "mode": "month",
            "month": month,
            "tongThucChi": str(total) if total is not None else None,
            "tongAnNgoai": str(outside_total),
            "eatOutMeals": outside,
            "batches": batches,
            "days": [
                {"date": day, "tongThucChi": str(value)} for day, value in sorted(days.items())
            ],
        }

    def expenses(self, account_id, month=None):
        rows = [
            row.to_dict()
            for row in self.client.collection("legacy_ChiTieuSinhHoat")
            .where(filter=FieldFilter("maTaiKhoan", "==", account_id))
            .stream()
        ]
        if month:
            rows = [row for row in rows if str(row["ngayChi"]).startswith(month)]
        rows.sort(key=lambda row: (row["ngayChi"], row["maChiTieu"]), reverse=True)
        items = [
            {
                "maChiTieu": row["maChiTieu"],
                "danhMuc": row["danhMuc"],
                "moTa": row["moTa"],
                "soTien": str(row["soTien"]),
                "ngayChi": row["ngayChi"],
            }
            for row in rows
        ]
        return {
            "items": items,
            "total": str(sum((Decimal(row["soTien"]) for row in rows), Decimal(0))),
        }

    def add_expense(self, account_id, category, description, amount, date):
        rows = [row.to_dict() for row in self.client.collection("legacy_ChiTieuSinhHoat").stream()]
        expense_id = max((row.get("maChiTieu", 0) for row in rows), default=0) + 1
        self.client.collection("legacy_ChiTieuSinhHoat").document(
            legacy_document_id(expense_id)
        ).set(
            {
                "maChiTieu": expense_id,
                "maTaiKhoan": account_id,
                "danhMuc": category,
                "moTa": description.strip(),
                "soTien": str(amount),
                "ngayChi": (date or dt.date.today()).isoformat(),
            }
        )
        return self.expenses(account_id)

    def delete_expense(self, account_id, expense_id):
        ref = self.client.collection("legacy_ChiTieuSinhHoat").document(
            legacy_document_id(expense_id)
        )
        row = ref.get().to_dict() if ref.get().exists else None
        if row is None or row.get("maTaiKhoan") != account_id:
            raise AuthError(404, "EXPENSE_NOT_FOUND", "Không tìm thấy khoản chi.")
        ref.delete()
        return self.expenses(account_id)

    def health(self, account_id):
        today = dt.datetime.now(dt.timezone.utc).date()
        rows = [
            row.to_dict()
            for row in self.client.collection("legacy_TheoDoiSucKhoe")
            .where(filter=FieldFilter("maTaiKhoan", "==", account_id))
            .stream()
        ]
        rows.sort(key=lambda row: row.get("ngayGhi", ""), reverse=True)
        rows = rows[:14]
        history = [
            {
                "ngayGhi": str(row.get("ngayGhi")),
                "canNang": float(row["canNang"]) if row.get("canNang") is not None else None,
                "soLyNuoc": int(row.get("soLyNuoc", 0)),
                "ghiChu": row.get("ghiChu"),
            }
            for row in reversed(rows)
        ]
        today_row = next(
            (row for row in rows if str(row.get("ngayGhi")) == today.isoformat()), None
        )
        weights = [item["canNang"] for item in history if item["canNang"] is not None]
        return {
            "today": today.isoformat(),
            "todayWater": int(today_row.get("soLyNuoc", 0)) if today_row else 0,
            "waterTarget": 8,
            "latestWeight": weights[-1] if weights else None,
            "weightDelta": round(weights[-1] - weights[0], 1) if len(weights) >= 2 else None,
            "history": history,
        }

    def update_health(self, account_id, weight=None, water=None, note=None):
        today = dt.datetime.now(dt.timezone.utc).date().isoformat()
        collection = self.client.collection("legacy_TheoDoiSucKhoe")
        ref = collection.document(legacy_document_id(account_id, today))
        snapshot = ref.get()
        if snapshot.exists:
            values = {}
            if weight is not None:
                values["canNang"] = str(weight)
            if water is not None:
                values["soLyNuoc"] = int(water)
            if note is not None:
                values["ghiChu"] = note.strip()[:200] or None
            if values:
                ref.set(values, merge=True)
        else:
            ref.set(
                {
                    "maTheoDoi": f"{account_id}:{today}",
                    "maTaiKhoan": account_id,
                    "ngayGhi": today,
                    "canNang": str(weight) if weight is not None else None,
                    "soLyNuoc": int(water or 0),
                    "ghiChu": note.strip()[:200] if note else None,
                }
            )
        result = self.health(account_id)
        result["message"] = "Đã cập nhật nhật ký sức khỏe hôm nay!"
        return result

    def gamification(self, account_id):
        today = dt.datetime.now(dt.timezone.utc).date()
        week_start = today - dt.timedelta(days=today.weekday())
        month = today.strftime("%Y-%m")
        cooked = []
        for snapshot in (
            self.client.collection("menus")
            .where(filter=FieldFilter("maTaiKhoan", "==", account_id))
            .stream()
        ):
            menu = snapshot.to_dict()
            for meal in menu.get("buaAn", []):
                if meal.get("daNau"):
                    date = str(meal.get("ngayAn", ""))[:10]
                    cooked.append((date, meal))
        dates = {dt.date.fromisoformat(date) for date, _ in cooked if len(date) == 10}
        cursor = today if today in dates else today - dt.timedelta(days=1)
        streak = 0
        while cursor in dates:
            streak += 1
            cursor -= dt.timedelta(days=1)
        week_count = sum(
            week_start.isoformat() <= date <= (week_start + dt.timedelta(days=6)).isoformat()
            for date, _ in cooked
        )
        month_count = sum(date.startswith(month) for date, _ in cooked)
        pantry_count = sum(
            1
            for _ in self.client.collection("legacy_TuLanhSinhVien")
            .where(filter=FieldFilter("maTaiKhoan", "==", account_id))
            .stream()
        )
        badges = [
            {
                "id": "first-cook",
                "title": "Đầu bếp phòng trọ",
                "desc": "Hoàn thành bữa tự nấu đầu tiên",
                "unlocked": bool(cooked),
            },
            {
                "id": "streak-3",
                "title": "Giữ lửa 3 ngày",
                "desc": "Chuỗi 3 ngày tự nấu liên tiếp",
                "unlocked": streak >= 3,
            },
            {
                "id": "saver-300k",
                "title": "Thánh tiết kiệm",
                "desc": "Tiết kiệm từ 300.000đ/tháng so với ăn quán",
                "unlocked": False,
            },
            {
                "id": "chef-15",
                "title": "Bậc thầy chăm bếp",
                "desc": "Tự nấu từ 15 bữa trong tháng",
                "unlocked": month_count >= 15,
            },
            {
                "id": "pantry-pro",
                "title": "Chủ tủ lạnh gọn gàng",
                "desc": "Quản lý từ 5 nguyên liệu sẵn có trong Tủ lạnh",
                "unlocked": pantry_count >= 5,
            },
        ]
        return {
            "month": month,
            "monthLabel": f"Tháng {today.month:02d}/{today.year}",
            "streakDays": streak,
            "cookedMealsWeek": week_count,
            "cookedMealsMonth": month_count,
            "cookedMealsTotal": len(cooked),
            "spentMonth": 0,
            "savedVsEatOutMonth": 0,
            "eatOutBenchmarkPerMeal": 40000,
            "favoriteCookedDish": None,
            "badges": badges,
            "challenges": [
                {
                    "id": "week-under-300k",
                    "title": "7 ngày dưới 300.000đ",
                    "progress": 0,
                    "target": 300000,
                    "unit": "VNĐ",
                    "completed": False,
                    "statusText": "Chưa có dữ liệu chi tiêu tuần này",
                },
                {
                    "id": "week-10-meals",
                    "title": "Tự nấu 10 bữa trong tuần",
                    "progress": week_count,
                    "target": 10,
                    "unit": "bữa",
                    "completed": week_count >= 10,
                    "statusText": f"{week_count} / 10 bữa đã nấu",
                },
                {
                    "id": "pantry-cleanup",
                    "title": "Dọn sạch tủ lạnh",
                    "progress": min(week_count, 3),
                    "target": 3,
                    "unit": "bữa",
                    "completed": pantry_count > 0 and week_count >= 3,
                    "statusText": f"Đang lưu {pantry_count} nguyên liệu · {week_count}/3 bữa tuần này",
                },
            ],
        }
