"""Aggregate the existing report contract from Firestore documents."""

import base64
import datetime as dt
import hashlib
import hmac
import json
from collections import Counter, defaultdict
from decimal import Decimal

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.xac_thuc.dich_vu import STUDENT, AuthError
from backend.app.quan_tri_vien.bao_cao.dich_vu import KEY, DichVuBaoCao, _tien_nguyen
from backend.app.sinh_vien.di_cho.dich_vu import VIETNAM_TIMEZONE


class FirestoreReportRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)

    def rows(self, collection):
        return self._rows(collection)

    def report(self, account_id, period="all", year=None, month=None):
        scope, label, y, m, start, end = DichVuBaoCao._gioi_han_ky(period, year, month)

        def included(value):
            if start is None:
                return True
            if value is None:
                return False
            day = dt.date.fromisoformat(str(value)[:10])
            return start <= day < end

        plans_all = self.rows("menus")
        plans = [row for row in plans_all if included(row["ngayBatDauTuan"])]
        meals_all = [meal for row in plans_all for meal in row.get("buaAn", [])]
        meals = [row for row in meals_all if included(row["ngayAn"])]
        outside = [row for row in self.rows("outside_meals") if included(row["ngayAn"])]
        profiles = self.rows("profiles")
        dishes = self.rows("dishes")
        versions = {
            version["maPhienBan"]: (dish, version)
            for dish in dishes
            for version in dish.get("phienBan", [])
        }
        current = {
            dish["maMon"]: version
            for dish in dishes
            for version in dish.get("phienBan", [])
            if version.get("trangThaiPhienBan") == "HIEU_LUC"
        }
        catalog = self.client.collection("catalog_detail_index").document("current").get()
        if not catalog.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục báo cáo.")
        ingredients = {row["maNguyenLieu"]: row for row in catalog.to_dict()["ingredients"]}
        groups = {row["maNhom"]: row["tenNhom"] for row in self.rows("ingredient_groups")}
        proposal_counts = dict(CHO_DUYET=0, CONG_KHAI=0, TU_CHOI=0, NGUNG_PHUC_VU=0)
        for proposal in self.rows("legacy_DeXuatMon"):
            state = proposal["trangThaiDuyet"]
            if state == "DA_DUYET":
                state = versions.get(proposal.get("maPhienBanSauDuyet"), ({}, {}))[0].get(
                    "trangThai"
                )
            if state not in proposal_counts:
                raise AuthError(409, "REPORT_SOURCE_INVALID", "Dữ liệu đề xuất không hợp lệ.")
            proposal_counts[state] += 1
        total_budget = sum((Decimal(str(row["nganSachChot"])) for row in plans), Decimal(0))
        budgets = (
            [Decimal(str(row["nganSachChot"])) for row in plans]
            if start
            else [
                Decimal(str(row["nganSachTuan"]))
                for row in profiles
                if row.get("nganSachTuan") is not None
            ]
        )
        budget_segments = {"< 400k": 0, "400k – 700k": 0, "> 700k": 0, "Chưa thiết lập": 0}
        diets = {
            "Ăn bình thường": 0,
            "Ăn chay trường": 0,
            "Ăn chay linh hoạt": 0,
            "Chưa thiết lập": 0,
        }
        households = {"1 người (ở riêng)": 0, "2+ người (nấu chung)": 0}
        diet_map = {
            "AN_MAN": "Ăn bình thường",
            "CHAY_TRUONG": "Ăn chay trường",
            "CHAY_LINH_HOAT": "Ăn chay linh hoạt",
        }
        tools = Counter()
        for profile in profiles:
            budget = (
                Decimal(str(profile["nganSachTuan"]))
                if profile.get("nganSachTuan") is not None
                else None
            )
            segment = (
                "Chưa thiết lập"
                if budget is None
                else "< 400k"
                if budget < 400000
                else "400k – 700k"
                if budget <= 700000
                else "> 700k"
            )
            budget_segments[segment] += 1
            diets[diet_map.get(profile.get("cheDoAn"), "Chưa thiết lập")] += 1
            households[
                "1 người (ở riêng)"
                if (profile.get("soNguoiAn") or 1) <= 1
                else "2+ người (nấu chung)"
            ] += 1
            tools.update(row["tenDungCu"] for row in profile.get("dungCu", []))
        amounts, quantities, group_amounts = (
            defaultdict(Decimal),
            defaultdict(Decimal),
            defaultdict(Decimal),
        )
        for meal in meals:
            for leaf in meal.get("nguyenLieuKeHoach", []):
                key = (leaf["tenNguyenLieuChot"], leaf["kyHieuDonViChot"])
                amounts[key] += Decimal(str(leaf["thanhTienChot"]))
                quantities[key] += Decimal(str(leaf["soLuongChot"]))
                ingredient = ingredients.get(leaf["maNguyenLieu"])
                if ingredient and ingredient.get("maNhom") in groups:
                    group_amounts[groups[ingredient["maNhom"]]] += Decimal(
                        str(leaf["thanhTienChot"])
                    )

        def top(counter):
            return [
                {"name": name, "count": count}
                for name, count in sorted(counter.items(), key=lambda pair: (-pair[1], pair[0]))[:5]
            ]

        pantry = self.rows("legacy_TuLanhSinhVien")
        pantry_names = Counter(
            ingredients[row["maNguyenLieu"]]["tenNguyenLieu"]
            for row in pantry
            if row["maNguyenLieu"] in ingredients
        )
        favorite_names = Counter(
            current[row["maMon"]]["tenMon"]
            for row in self.rows("legacy_MonYeuThich")
            if row["maMon"] in current
        )
        planned_names = Counter(
            versions[link["maPhienBan"]][1]["tenMon"]
            for meal in meals_all
            for link in meal.get("monTrongBua", [])
            if link["maPhienBan"] in versions
        )
        available = {
            (batch["maDotMua"], line["maNguyenLieu"])
            for batch in self.rows("shopping_batches")
            for line in batch.get("nguyenLieuDot", [])
            if line.get("daCoSan")
        }
        savings = sum(
            (
                Decimal(str(leaf["thanhTienChot"]))
                for meal in meals_all
                for leaf in meal.get("nguyenLieuKeHoach", [])
                if (meal.get("maDotMua"), leaf["maNguyenLieu"]) in available
            ),
            Decimal(0),
        )
        if period == "month":
            chart = {
                i: dict(key=i, label=f"Tuần {i}", gmv=0, eatOut=0, plans=0) for i in range(1, 5)
            }
        elif period == "year":
            chart = {i: dict(key=i, label=f"T{i}", gmv=0, eatOut=0, plans=0) for i in range(1, 13)}
        else:
            chart = {}
        for source, field, value, count in [
            (plans, "ngayBatDauTuan", "nganSachChot", True),
            (outside, "ngayAn", "chiPhi", False),
        ]:
            for row in source:
                date = dt.date.fromisoformat(str(row[field])[:10])
                key = (
                    min(4, (date.day - 1) // 7 + 1)
                    if period == "month"
                    else date.month
                    if period == "year"
                    else (date.year, date.month)
                )
                bucket = chart.setdefault(
                    key, dict(label=f"T{date.month}/{date.year}", gmv=0, eatOut=0, plans=0)
                )
                bucket["gmv" if count else "eatOut"] += _tien_nguyen(row[value])
                bucket["plans"] += int(count)
        report = dict(
            scope=scope,
            scopeLabel=label,
            period=period,
            year=y,
            month=m,
            generatedAt=dt.datetime.now(dt.timezone.utc).astimezone(VIETNAM_TIMEZONE).isoformat(),
            students=sum(
                row.get("vaiTro") == STUDENT and included(row.get("ngayTao"))
                for row in self.rows("accounts")
            ),
            plans=len(plans),
            proposals=proposal_counts,
            proposalTotal=sum(proposal_counts.values()),
            commercial=dict(
                totalBudgetGMV=_tien_nguyen(total_budget),
                avgWeeklyBudget=_tien_nguyen(sum(budgets) / len(budgets)) if budgets else 0,
                totalMeals=len(meals),
                batchMeals=sum((meal.get("heSoNauGop") or 1) > 1 for meal in meals),
                eatOutMeals=len(outside),
                eatOutGMV=_tien_nguyen(
                    sum((Decimal(str(row["chiPhi"])) for row in outside), Decimal(0))
                ),
                activeDishes=sum(row.get("trangThai") == "CONG_KHAI" for row in dishes),
                riceCookerDishes=sum(
                    row.get("trangThai") == "CONG_KHAI"
                    and current.get(row["maMon"], {}).get("loaiMon")
                    in {"KHO", "LUOC_HAP", "CANH", "MON_TINH_BOT"}
                    for row in dishes
                ),
                topIngredients=[
                    dict(
                        name=key[0],
                        unit=key[1],
                        quantity=round(float(quantities[key]), 2),
                        amount=_tien_nguyen(amounts[key]),
                    )
                    for key in sorted(amounts, key=lambda key: (-amounts[key], key))[:5]
                ],
                chart=[chart[key] for key in sorted(chart)[-12:]],
                groupSpending=[
                    dict(name=name, amount=_tien_nguyen(amount))
                    for name, amount in sorted(
                        group_amounts.items(), key=lambda pair: (-pair[1], pair[0])
                    )
                    if _tien_nguyen(amount) > 0
                ],
            ),
            recommendationInsights=dict(
                budgetSegments=[dict(label=k, count=v) for k, v in budget_segments.items()],
                dietDistribution=[dict(label=k, count=v) for k, v in diets.items()],
                householdSegments=[dict(label=k, count=v) for k, v in households.items()],
                topTools=top(tools),
                pantryUsers=len({row["maTaiKhoan"] for row in pantry}),
                pantryItemsTotal=len(pantry),
                pantrySavedItems=len(available),
                pantrySavingsTotal=_tien_nguyen(savings),
                topPantryIngredients=top(pantry_names),
                topFavorites=top(favorite_names),
                topPlannedDishes=top(planned_names),
            ),
        )
        content = (
            base64.urlsafe_b64encode(
                json.dumps(
                    dict(account=account_id, report=report),
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode()
            )
            .decode()
            .rstrip("=")
        )
        return report | {
            "exportToken": content
            + "."
            + hmac.new(KEY, content.encode(), hashlib.sha256).hexdigest()
        }
