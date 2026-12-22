"""Firestore access for the admin ingredient catalog."""

import hashlib
import json
import unicodedata
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from google.cloud import firestore
from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.firebase import legacy_document_id, transaction_snapshot
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError, DichVuXacThuc


class FirestoreIngredientCatalogRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)

    @staticmethod
    def _token(result):
        return hashlib.sha256(
            json.dumps(result, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()

    @staticmethod
    def _detail_row(ingredient):
        result = {key: value for key, value in ingredient.items() if key != "donViQuyDoi"}
        if result.get("giaThamChieu") is not None:
            result["giaThamChieu"] = str(result["giaThamChieu"])
        result["factors"] = [
            {"maDonVi": row["maDonVi"], "heSoQuyDoi": str(row["heSoQuyDoi"])}
            for row in sorted(ingredient.get("donViQuyDoi", []), key=lambda row: row["maDonVi"])
        ]
        result["token"] = FirestoreIngredientCatalogRepository._token(result)
        return result

    def _catalog(self):
        snapshot = self.client.collection("catalog_detail_index").document("current").get()
        if not snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục nguyên liệu.")
        return snapshot.to_dict()

    def meta(self):
        groups = [row.to_dict() for row in self.client.collection("ingredient_groups").stream()]
        units = [row.to_dict() for row in self.client.collection("units").stream()]
        groups.sort(key=lambda row: row["maNhom"])
        units.sort(key=lambda row: row["maDonVi"])
        return {"groups": groups, "units": units}

    def detail(self, identity):
        catalog = self._catalog()
        ingredient = next(
            (row for row in catalog.get("ingredients", []) if row["maNguyenLieu"] == identity),
            None,
        )
        if ingredient is None:
            raise AuthError(404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu.")
        return self._detail_row(ingredient)

    def list(self, query="", group=None, state=None):
        catalog = self._catalog()
        rows = [row for row in catalog.get("ingredients", []) if row.get("trangThai") != "RIENG_TU"]
        if query.strip():
            try:
                key = QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(query)
            except ValueError:
                raise AuthError(422, "INVALID_SEARCH", "Nội dung tìm kiếm không hợp lệ.") from None
            rows = [
                row
                for row in rows
                if key in unicodedata.normalize("NFC", row["tenNguyenLieu"]).casefold()
            ]
        if group is not None:
            rows = [row for row in rows if row.get("maNhom") == group]
        if state is not None:
            rows = [row for row in rows if row.get("trangThai") == state]
        rows.sort(key=lambda row: row["maNguyenLieu"])
        return [
            {
                **{key: value for key, value in row.items() if key != "donViQuyDoi"},
                "giaThamChieu": (
                    str(row["giaThamChieu"]) if row.get("giaThamChieu") is not None else None
                ),
            }
            for row in rows
        ]

    def price_history(self, identity):
        rows = [
            snapshot.to_dict()
            for snapshot in self.client.collection("legacy_LichSuGiaNguyenLieu")
            .where(filter=FieldFilter("maNguyenLieu", "==", identity))
            .stream()
        ]
        rows.sort(key=lambda row: row["maLichSu"], reverse=True)
        items = []
        for row in rows[:30]:
            account_id = row.get("maNguoiSua")
            account = (
                self.client.collection("accounts").document(str(account_id)).get().to_dict()
                if account_id is not None
                else None
            )
            items.append(
                {
                    "maLichSu": row["maLichSu"],
                    "giaCu": str(row["giaCu"]) if row.get("giaCu") is not None else None,
                    "giaMoi": str(row["giaMoi"]),
                    "lyDo": row.get("lyDo"),
                    "nguoiSua": (account or {}).get("hoTen") or "Quản trị viên",
                    "ngayCapNhat": self._sql_datetime(row["ngayCapNhat"]),
                }
            )
        return {"maNguyenLieu": identity, "items": items}

    @staticmethod
    def _sql_datetime(value):
        if isinstance(value, datetime):
            return str(value)
        try:
            return str(datetime.fromisoformat(str(value)))
        except ValueError:
            raise AuthError(
                503, "CATALOG_INCONSISTENT", "Lịch sử giá nguyên liệu có ngày cập nhật không hợp lệ."
            ) from None

    def impact(self, identity):
        ingredient = self.detail(identity)
        recipes = []
        for snapshot in self.client.collection("dishes").stream():
            dish = snapshot.to_dict()
            for version in dish.get("phienBan", []):
                if any(
                    str(line.get("maNguyenLieu")) == str(identity)
                    for line in version.get("nguyenLieu", [])
                ):
                    recipes.append(
                        (
                            (dish["maMon"], version["maPhienBan"]),
                            {
                                "maMon": dish["maMon"],
                                "tenMon": version["tenMon"],
                                "trangThaiPhienBan": version["trangThaiPhienBan"],
                                "trangThai": dish["trangThai"],
                            },
                        )
                    )
        recipes.sort(key=lambda item: item[0])
        return {"ingredient": ingredient, "recipes": [item[1] for item in recipes]}

    @staticmethod
    def _sequence_value(snapshot, name):
        if not snapshot.exists:
            raise AuthError(
                503,
                "FIRESTORE_SEQUENCE_NOT_READY",
                f"Chưa đồng bộ bộ đếm {name}; thao tác ghi đã được dừng an toàn.",
            )
        value = snapshot.to_dict().get("next_id")
        if type(value) is not int or value <= 0 or value > 9223372036854775807:
            raise AuthError(
                503, "FIRESTORE_SEQUENCE_INVALID", f"Bộ đếm {name} không hợp lệ."
            )
        return value

    @staticmethod
    def _validate_name(value):
        try:
            value = unicodedata.normalize("NFC", " ".join(value.split()).casefold())
            valid_length = len(value.encode("utf-16-le")) // 2 <= 200
        except (AttributeError, UnicodeEncodeError):
            valid_length = False
            value = ""
        if not value or not valid_length:
            raise AuthError(422, "INVALID_NAME", "Tên nguyên liệu không hợp lệ.")
        return value

    @staticmethod
    def _normalize_factors(old, payload):
        factors = {
            row["maDonVi"]: Decimal(str(row["heSoQuyDoi"]))
            for row in (old or {}).get("donViQuyDoi", [])
        }
        supplied = {}
        for row in payload.get("factors", []):
            unit_id = row["maDonVi"]
            factor = Decimal(str(row["heSoQuyDoi"]))
            if factor <= 0:
                raise AuthError(422, "INVALID_CONVERSION", "Hệ số quy đổi phải lớn hơn 0.")
            if unit_id in supplied and supplied[unit_id] != factor:
                raise AuthError(
                    422, "CONFLICTING_CONVERSION", "Một đơn vị có nhiều hệ số mâu thuẫn."
                )
            supplied[unit_id] = factor
        factors.update(supplied)
        standard = payload["maDonViChuan"]
        if standard in supplied and supplied[standard] != 1:
            raise AuthError(
                422,
                "INVALID_STANDARD_FACTOR",
                "Một đơn vị chuẩn phải tương đương một đơn vị chuẩn.",
            )
        factors[standard] = Decimal(1)
        if payload["maDonViTinhGia"] not in factors:
            raise AuthError(
                422,
                "PRICE_CONVERSION_REQUIRED",
                "Vui lòng nhập hệ số quy đổi cho đơn vị tính giá.",
            )
        return factors, set(supplied)

    @staticmethod
    def _replace_index_rows(index, key, value):
        rows = list(index.get("items", []))
        for position, row in enumerate(rows):
            if row.get(key) == value[key]:
                rows[position] = value
                break
        else:
            rows.append(value)
        rows.sort(key=lambda row: row[key])
        index["items"] = rows
        return index

    def save(self, payload, identity=None):
        requested_identity = identity
        initial_ingredient_ref = (
            self.client.collection("ingredients").document(identity) if identity else None
        )
        catalog_ref = self.client.collection("catalog_detail_index").document("current")
        profile_ref = self.client.collection("catalog_profile_index").document("ingredients")
        ingredient_sequence_ref = self.client.collection("migration_meta").document(
            "ingredient_sequence"
        )
        price_sequence_ref = self.client.collection("migration_meta").document(
            "ingredient_price_history_sequence"
        )

        @firestore.transactional
        def persist(transaction):
            identity = requested_identity
            ingredient_ref = initial_ingredient_ref
            catalog_snapshot = transaction_snapshot(transaction, catalog_ref)
            profile_snapshot = transaction_snapshot(transaction, profile_ref)
            sequence_snapshot = transaction_snapshot(transaction, ingredient_sequence_ref)
            price_sequence_snapshot = transaction_snapshot(transaction, price_sequence_ref)
            if not catalog_snapshot.exists or not profile_snapshot.exists:
                raise AuthError(
                    503, "CATALOG_UNAVAILABLE", "Chưa thể cập nhật danh mục nguyên liệu."
                )
            catalog = catalog_snapshot.to_dict()
            profile_index = profile_snapshot.to_dict()
            ingredients = list(catalog.get("ingredients", []))

            old = None
            if identity is not None:
                old = next(
                    (row for row in ingredients if row.get("maNguyenLieu") == identity), None
                )
                if old is None:
                    raise AuthError(
                        404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu."
                    )
                saved_snapshot = transaction_snapshot(transaction, ingredient_ref)
                if not saved_snapshot.exists:
                    raise AuthError(
                        503,
                        "CATALOG_INCONSISTENT",
                        "Danh mục nguyên liệu chưa đồng bộ đầy đủ.",
                    )
                current_detail = self._detail_row(old)
                if payload.get("expectedToken") != current_detail["token"]:
                    raise AuthError(
                        409,
                        "CATALOG_CHANGED",
                        "Bản ghi đã thay đổi. Vui lòng tải lại danh sách.",
                    )

            name = self._validate_name(payload.get("tenNguyenLieu"))
            duplicate = next(
                (
                    row
                    for row in ingredients
                    if row.get("maNguyenLieu") != identity
                    and row.get("trangThai") != "RIENG_TU"
                    and row.get("tenNguyenLieu") == name
                ),
                None,
            )
            if duplicate:
                status = (
                    "Đang sử dụng"
                    if duplicate.get("trangThai") == "DANG_SU_DUNG"
                    else "Ngừng sử dụng"
                )
                raise AuthError(
                    409,
                    "DUPLICATE_INGREDIENT",
                    f"Nguyên liệu này đã tồn tại trong danh mục: "
                    f"{duplicate['maNguyenLieu']} — {status}.",
                )

            if identity is None:
                sequence = self._sequence_value(sequence_snapshot, "mã nguyên liệu")
                highest_code = max(
                    (
                        int(row["maNguyenLieu"][2:])
                        for row in ingredients
                        if isinstance(row.get("maNguyenLieu"), str)
                        and row["maNguyenLieu"].startswith("NL")
                        and row["maNguyenLieu"][2:].isdigit()
                    ),
                    default=0,
                )
                if sequence <= highest_code:
                    raise AuthError(
                        503,
                        "FIRESTORE_SEQUENCE_COLLISION",
                        "Bộ đếm mã nguyên liệu không vượt mã đã staging; thao tác đã được dừng.",
                    )
                identity = f"NL{sequence}"
                ingredient_ref = self.client.collection("ingredients").document(identity)
                if transaction_snapshot(transaction, ingredient_ref).exists or any(
                    row.get("maNguyenLieu") == identity for row in ingredients
                ):
                    raise AuthError(
                        503,
                        "FIRESTORE_SEQUENCE_COLLISION",
                        "Bộ đếm mã nguyên liệu trùng dữ liệu hiện có; thao tác đã được dừng.",
                    )

            group_ref = self.client.collection("ingredient_groups").document(
                str(payload["maNhom"])
            )
            group_snapshot = transaction_snapshot(transaction, group_ref)
            factors, supplied_units = self._normalize_factors(old, payload)
            if old and payload["maDonViChuan"] != old["maDonViChuan"]:
                if not {row["maDonVi"] for row in old.get("donViQuyDoi", [])} <= supplied_units:
                    raise AuthError(
                        422,
                        "CONVERSION_REBASE_INCOMPLETE",
                        "Đổi đơn vị chuẩn cần khai báo lại đầy đủ các quy đổi đang có.",
                    )
                dishes = self.client.collection("dishes").stream(transaction=transaction)
                for snapshot in dishes:
                    dish = snapshot.to_dict()
                    if any(
                        str(line.get("maNguyenLieu")) == str(identity)
                        for version in dish.get("phienBan", [])
                        for line in version.get("nguyenLieu", [])
                    ):
                        raise AuthError(
                            422,
                            "STANDARD_UNIT_IN_USE",
                            "Nguyên liệu đã được sử dụng trong công thức. "
                            "Vui lòng giữ đơn vị chuẩn và cập nhật thông tin quy đổi.",
                        )

            unit_refs = {
                unit_id: self.client.collection("units").document(str(unit_id))
                for unit_id in factors
            }
            unit_snapshots = {
                unit_id: transaction_snapshot(transaction, reference) for unit_id, reference in unit_refs.items()
            }
            if not group_snapshot.exists or any(
                not snapshot.exists for snapshot in unit_snapshots.values()
            ):
                raise AuthError(
                    422,
                    "INVALID_CATALOG_REFERENCE",
                    "Nhóm hoặc đơn vị không hợp lệ.",
                )

            old_price = (
                Decimal(str(old["giaThamChieu"]))
                if old is not None and old.get("giaThamChieu") is not None
                else None
            )
            new_price = Decimal(str(payload["giaThamChieu"]))
            if new_price <= 0:
                raise AuthError(422, "INVALID_PRICE", "Giá tham chiếu phải lớn hơn 0.")

            price_history_ref = None
            history_id = None
            price_changed = old_price is not None and old_price != new_price
            if price_changed:
                history_id = self._sequence_value(
                    price_sequence_snapshot, "lịch sử giá nguyên liệu"
                )
                price_history_ref = self.client.collection(
                    "legacy_LichSuGiaNguyenLieu"
                ).document(legacy_document_id(history_id))
                if transaction_snapshot(transaction, price_history_ref).exists:
                    raise AuthError(
                        503,
                        "FIRESTORE_SEQUENCE_COLLISION",
                        "Bộ đếm lịch sử giá trùng dữ liệu hiện có; thao tác đã được dừng.",
                    )

            if old is None:
                saved = {
                    "maNguyenLieu": identity,
                    "trangThai": "DANG_SU_DUNG",
                    "maDeXuatNguon": None,
                    "nhomThayThe": None,
                }
            else:
                saved = dict(old)
            saved.update(
                {
                    "tenNguyenLieu": name,
                    "maNhom": payload["maNhom"],
                    "maDonViChuan": payload["maDonViChuan"],
                    "maDonViTinhGia": payload["maDonViTinhGia"],
                    "giaThamChieu": f"{new_price:.2f}",
                    "donViQuyDoi": [
                        {"maDonVi": unit_id, "heSoQuyDoi": f"{factor:.6f}"}
                        for unit_id, factor in sorted(factors.items())
                    ],
                }
            )
            if "duongDanAnh" in payload:
                saved["duongDanAnh"] = payload["duongDanAnh"]
            elif old is None:
                saved["duongDanAnh"] = None

            ingredients = [
                saved if row.get("maNguyenLieu") == identity else row for row in ingredients
            ]
            if old is None:
                ingredients.append(saved)
            catalog["ingredients"] = ingredients
            if len(json.dumps(catalog, ensure_ascii=False).encode("utf-8")) > 900_000:
                raise AuthError(
                    503, "CATALOG_INDEX_TOO_LARGE", "Danh mục vượt giới hạn lưu trữ an toàn."
                )
            profile_index = self._replace_index_rows(
                profile_index,
                "maNguyenLieu",
                {
                    "maNguyenLieu": identity,
                    "tenNguyenLieu": name,
                    "trangThai": saved["trangThai"],
                },
            )

            transaction.set(catalog_ref, catalog)
            transaction.set(profile_ref, profile_index)
            transaction.set(ingredient_ref, saved)
            if old is None:
                transaction.set(ingredient_sequence_ref, {"next_id": int(identity[2:]) + 1})
            if price_changed:
                transaction.set(
                    price_history_ref,
                    {
                        "maLichSu": history_id,
                        "maNguyenLieu": identity,
                        "giaCu": f"{old_price:.2f}",
                        "giaMoi": f"{new_price:.2f}",
                        "maNguoiSua": None,
                        "lyDo": "Cập nhật đơn lẻ từ QTV",
                        "ngayCapNhat": DichVuXacThuc.gio_utc().isoformat(),
                    },
                )
                transaction.set(
                    price_sequence_ref, {"next_id": history_id + 1}
                )
            return self._detail_row(saved)

        return persist(self.client.transaction())

    def stop(self, identity, expected_token):
        ingredient_ref = self.client.collection("ingredients").document(identity)
        catalog_ref = self.client.collection("catalog_detail_index").document("current")
        profile_ref = self.client.collection("catalog_profile_index").document("ingredients")

        @firestore.transactional
        def persist(transaction):
            catalog_snapshot = transaction_snapshot(transaction, catalog_ref)
            profile_snapshot = transaction_snapshot(transaction, profile_ref)
            ingredient_snapshot = transaction_snapshot(transaction, ingredient_ref)
            if not catalog_snapshot.exists or not profile_snapshot.exists:
                raise AuthError(
                    503, "CATALOG_UNAVAILABLE", "Chưa thể cập nhật danh mục nguyên liệu."
                )
            catalog = catalog_snapshot.to_dict()
            profile_index = profile_snapshot.to_dict()
            ingredients = list(catalog.get("ingredients", []))
            old = next(
                (row for row in ingredients if row.get("maNguyenLieu") == identity), None
            )
            if old is None or not ingredient_snapshot.exists:
                raise AuthError(404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu.")
            detail = self._detail_row(old)
            if detail["token"] != expected_token or old.get("trangThai") != "DANG_SU_DUNG":
                raise AuthError(
                    409,
                    "CATALOG_CHANGED",
                    "Bản ghi hoặc trạng thái đã thay đổi. Vui lòng tải lại danh sách.",
                )
            updated = dict(old, trangThai="NGUNG_SU_DUNG")
            catalog["ingredients"] = [
                updated if row.get("maNguyenLieu") == identity else row
                for row in ingredients
            ]
            profile_index = self._replace_index_rows(
                profile_index,
                "maNguyenLieu",
                {
                    "maNguyenLieu": identity,
                    "tenNguyenLieu": updated["tenNguyenLieu"],
                    "trangThai": updated["trangThai"],
                },
            )
            transaction.set(catalog_ref, catalog)
            transaction.set(profile_ref, profile_index)
            transaction.set(ingredient_ref, updated)
            return self._detail_row(updated)

        return persist(self.client.transaction())

    def bulk_price(self, admin_id, percent, group=None, reason=None):
        percent = Decimal(str(percent))
        if percent < Decimal("-50") or percent > Decimal("100") or percent == 0:
            raise AuthError(
                422,
                "INVALID_PERCENT",
                "Phần trăm điều chỉnh phải khác 0 và nằm trong khoảng -50% đến +100%.",
            )
        catalog_ref = self.client.collection("catalog_detail_index").document("current")
        sequence_ref = self.client.collection("migration_meta").document(
            "ingredient_price_history_sequence"
        )

        @firestore.transactional
        def persist(transaction):
            catalog_snapshot = transaction_snapshot(transaction, catalog_ref)
            sequence_snapshot = transaction_snapshot(transaction, sequence_ref)
            if not catalog_snapshot.exists:
                raise AuthError(
                    503, "CATALOG_UNAVAILABLE", "Chưa thể cập nhật giá nguyên liệu."
                )
            catalog = catalog_snapshot.to_dict()
            eligible = [
                row
                for row in catalog.get("ingredients", [])
                if row.get("trangThai") == "DANG_SU_DUNG"
                and row.get("giaThamChieu") is not None
                and (group is None or row.get("maNhom") == group)
            ]
            factor = Decimal(1) + percent / Decimal(100)
            changes = []
            for row in eligible:
                old_price = Decimal(str(row["giaThamChieu"]))
                raw_new = old_price * factor
                if raw_new >= Decimal("1000"):
                    new_price = (raw_new / Decimal("1000")).quantize(
                        Decimal("1"), rounding=ROUND_HALF_UP
                    ) * Decimal("1000")
                else:
                    new_price = raw_new.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
                if new_price < 0:
                    new_price = Decimal(0)
                if new_price >= Decimal("10000000000000000"):
                    raise AuthError(
                        422,
                        "INVALID_PRICE",
                        "Giá sau điều chỉnh vượt giới hạn lưu trữ.",
                    )
                if new_price != old_price:
                    changes.append((row, old_price, new_price))
            if not changes:
                return {
                    "updated": 0,
                    "percent": str(percent),
                    "message": f"Đã cập nhật giá cho 0 nguyên liệu ({percent:+}%).",
                }
            if len(changes) * 2 + 2 > 500:
                raise AuthError(
                    503,
                    "BULK_PRICE_LIMIT",
                    "Số nguyên liệu vượt giới hạn cập nhật an toàn của Firestore.",
                )
            history_id = self._sequence_value(
                sequence_snapshot, "lịch sử giá nguyên liệu"
            )
            if history_id + len(changes) - 1 > 9223372036854775807:
                raise AuthError(
                    503,
                    "FIRESTORE_SEQUENCE_INVALID",
                    "Bộ đếm lịch sử giá vượt giới hạn BIGINT.",
                )
            ingredient_refs = {
                row["maNguyenLieu"]: self.client.collection("ingredients").document(
                    row["maNguyenLieu"]
                )
                for row, _, _ in changes
            }
            history_refs = [
                self.client.collection("legacy_LichSuGiaNguyenLieu").document(
                    legacy_document_id(history_id + offset)
                )
                for offset in range(len(changes))
            ]
            ingredient_snapshots = {
                identity: transaction_snapshot(transaction, reference)
                for identity, reference in ingredient_refs.items()
            }
            history_snapshots = [
                transaction_snapshot(transaction, reference) for reference in history_refs
            ]
            if any(not snapshot.exists for snapshot in ingredient_snapshots.values()):
                raise AuthError(
                    503,
                    "CATALOG_INCONSISTENT",
                    "Danh mục nguyên liệu chưa đồng bộ đầy đủ.",
                )
            if any(snapshot.exists for snapshot in history_snapshots):
                raise AuthError(
                    503,
                    "FIRESTORE_SEQUENCE_COLLISION",
                    "Bộ đếm lịch sử giá trùng dữ liệu hiện có; thao tác đã được dừng.",
                )

            changed_by_id = {}
            for offset, (row, old_price, new_price) in enumerate(changes):
                identity = row["maNguyenLieu"]
                updated = dict(row, giaThamChieu=f"{new_price:.2f}")
                changed_by_id[identity] = updated
                transaction.set(ingredient_refs[identity], updated)
                transaction.set(
                    history_refs[offset],
                    {
                        "maLichSu": history_id + offset,
                        "maNguyenLieu": identity,
                        "giaCu": f"{old_price:.2f}",
                        "giaMoi": f"{new_price:.2f}",
                        "maNguoiSua": admin_id,
                        "lyDo": (
                            (reason or "").strip()
                            or f"Điều chỉnh hàng loạt {percent:+}%"
                        )[:200],
                        "ngayCapNhat": DichVuXacThuc.gio_utc().isoformat(),
                    },
                )
            catalog["ingredients"] = [
                changed_by_id.get(row["maNguyenLieu"], row)
                for row in catalog.get("ingredients", [])
            ]
            if len(json.dumps(catalog, ensure_ascii=False).encode("utf-8")) > 900_000:
                raise AuthError(
                    503, "CATALOG_INDEX_TOO_LARGE", "Danh mục vượt giới hạn lưu trữ an toàn."
                )
            transaction.set(catalog_ref, catalog)
            transaction.set(
                sequence_ref, {"next_id": history_id + len(changes)}
            )
            return {
                "updated": len(changes),
                "percent": str(percent),
                "message": (
                    f"Đã cập nhật giá cho {len(changes)} nguyên liệu ({percent:+}%)."
                ),
            }

        return persist(self.client.transaction())

    def bulk_import(self, rows):
        groups = {
            row["tenNhom"].strip().casefold(): row["maNhom"]
            for snapshot in self.client.collection("ingredient_groups").stream()
            if (row := snapshot.to_dict()).get("tenNhom")
        }
        units = {}
        for snapshot in self.client.collection("units").stream():
            row = snapshot.to_dict()
            if row.get("kyHieu"):
                units[row["kyHieu"].strip().casefold()] = row["maDonVi"]
            if row.get("tenDonVi"):
                units[row["tenDonVi"].strip().casefold()] = row["maDonVi"]

        existing_groups = {}
        create_groups = {}
        for index, row in enumerate(rows, 1):
            identity = (row.get("maNguyenLieu") or "").strip()
            target = create_groups if not identity else existing_groups
            key = identity if identity else (row.get("tenNguyenLieu") or "").strip().casefold()
            target.setdefault(key, []).append((index, row))

        catalog_ref = self.client.collection("catalog_detail_index").document("current")
        profile_ref = self.client.collection("catalog_profile_index").document("ingredients")
        sequence_ref = self.client.collection("migration_meta").document("ingredient_sequence")
        needs_sequence = bool(create_groups)
        ingredient_collection = self.client.collection("ingredients")

        @firestore.transactional
        def persist(transaction):
            catalog_snapshot = transaction_snapshot(transaction, catalog_ref)
            profile_snapshot = transaction_snapshot(transaction, profile_ref)
            sequence_snapshot = transaction_snapshot(transaction, sequence_ref) if needs_sequence else None
            if not catalog_snapshot.exists or not profile_snapshot.exists:
                raise AuthError(
                    503, "CATALOG_UNAVAILABLE", "Chưa thể cập nhật danh mục nguyên liệu."
                )
            catalog = catalog_snapshot.to_dict()
            profile_index = profile_snapshot.to_dict()
            ingredients = list(catalog.get("ingredients", []))
            current_by_id = {row["maNguyenLieu"]: row for row in ingredients}

            updates = []
            skipped = 0
            for identity, indexed_rows in existing_groups.items():
                current = current_by_id.get(identity)
                if current is None:
                    skipped += 1
                    continue
                first_index, first = indexed_rows[0]
                values = {}
                name = first.get("tenNguyenLieu")
                if name and name.strip():
                    values["tenNguyenLieu"] = name.strip()
                raw_price = first.get("giaThamChieu")
                if raw_price is not None and str(raw_price).strip():
                    try:
                        price = Decimal(str(raw_price).strip().replace(",", ""))
                        if not price.is_finite():
                            raise AuthError(
                                422,
                                "INVALID_PRICE",
                                f"Dòng {first_index} ({identity}): giá không hợp lệ.",
                            )
                        if price > 0:
                            if price >= Decimal("10000000000000000"):
                                raise AuthError(
                                    422,
                                    "INVALID_PRICE",
                                    f"Dòng {first_index} ({identity}): giá vượt giới hạn.",
                                )
                            values["giaThamChieu"] = price.quantize(
                                Decimal("0.01"), rounding=ROUND_HALF_UP
                            )
                    except AuthError:
                        raise
                    except InvalidOperation:
                        pass
                if first.get("trangThai"):
                    values["trangThai"] = first["trangThai"]
                group_name = first.get("tenNhom")
                if group_name and group_name.strip():
                    mapped = groups.get(group_name.strip().casefold())
                    if mapped is not None:
                        values["maNhom"] = mapped
                elif first.get("maNhom") is not None:
                    values["maNhom"] = first["maNhom"]
                standard_label = first.get("donViChuan")
                if standard_label and standard_label.strip():
                    mapped = units.get(standard_label.strip().casefold())
                    if mapped is not None:
                        values["maDonViChuan"] = mapped
                elif first.get("maDonViChuan") is not None:
                    values["maDonViChuan"] = first["maDonViChuan"]
                price_unit_label = first.get("donViTinhGia")
                if price_unit_label and price_unit_label.strip():
                    mapped = units.get(price_unit_label.strip().casefold())
                    if mapped is not None:
                        values["maDonViTinhGia"] = mapped
                elif first.get("maDonViTinhGia") is not None:
                    values["maDonViTinhGia"] = first["maDonViTinhGia"]
                diff = {}
                for key, value in values.items():
                    old_value = current.get(key)
                    if key == "giaThamChieu":
                        changed = old_value is None or Decimal(str(old_value)) != value
                        stored_value = f"{value:.2f}"
                    else:
                        changed = old_value != value
                    if changed:
                        diff[key] = (
                            stored_value if key == "giaThamChieu" else value
                        )

                new_factors = {}
                has_factor_data = False
                for row_index, factor_row in indexed_rows:
                    unit_id = factor_row.get("quyDoi_maDonVi")
                    label = factor_row.get("quyDoi_kyHieu")
                    if unit_id is None and label and label.strip():
                        unit_id = units.get(label.strip().casefold())
                    raw_factor = str(factor_row.get("quyDoi_heSo") or "").strip().replace(",", ".")
                    if unit_id is not None and raw_factor:
                        has_factor_data = True
                        try:
                            factor_value = Decimal(raw_factor)
                        except InvalidOperation:
                            raise AuthError(
                                422,
                                "INVALID_FACTOR",
                                f"Dòng {row_index} ({identity}): Hệ số quy đổi "
                                f"'{raw_factor}' không hợp lệ.",
                            ) from None
                        if (
                            not factor_value.is_finite()
                            or factor_value <= 0
                            or factor_value >= Decimal("1000000000000")
                        ):
                            raise AuthError(
                                422,
                                "INVALID_FACTOR",
                                f"Dòng {row_index} ({identity}): Hệ số quy đổi phải lớn hơn 0.",
                            )
                        new_factors[int(unit_id)] = factor_value.normalize()
                current_factors = {
                    row["maDonVi"]: Decimal(str(row["heSoQuyDoi"])).normalize()
                    for row in current.get("donViQuyDoi", [])
                }
                factors_changed = has_factor_data and new_factors != current_factors
                if not diff and not factors_changed:
                    skipped += 1
                    continue
                updated = dict(current, **diff)
                if factors_changed:
                    updated["donViQuyDoi"] = [
                        {
                            "maDonVi": unit_id,
                            "heSoQuyDoi": f"{factor.quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP):.6f}",
                        }
                        for unit_id, factor in sorted(new_factors.items())
                    ]
                updates.append(
                    {
                        "identity": identity,
                        "updated": updated,
                        "unit_ids": set(new_factors) if factors_changed else set(),
                    }
                )

            create_plans = []
            for name_key, indexed_rows in create_groups.items():
                first_index, _ = indexed_rows[0]

                def pick(attribute):
                    for _, row in indexed_rows:
                        value = row.get(attribute)
                        if value is not None and str(value).strip():
                            return value
                    return None

                raw_name = (pick("tenNguyenLieu") or "").strip()
                try:
                    name = self._validate_name(raw_name)
                except AuthError as error:
                    raise AuthError(
                        error.status,
                        error.code,
                        f"Dòng {first_index}: Nguyên liệu mới cần có tên hợp lệ.",
                    ) from error
                group_id = pick("maNhom")
                if group_id is None:
                    group_name = pick("tenNhom")
                    group_id = groups.get(str(group_name).strip().casefold()) if group_name else None
                if group_id is None:
                    raise AuthError(
                        422,
                        "INVALID_GROUP",
                        f"Nguyên liệu mới '{raw_name}' (dòng {first_index}): "
                        "Thiếu hoặc sai nhóm (maNhom / tenNhom).",
                    )
                standard_id = pick("maDonViChuan")
                if standard_id is None:
                    label = pick("donViChuan")
                    standard_id = units.get(str(label).strip().casefold()) if label else None
                if standard_id is None:
                    raise AuthError(
                        422,
                        "INVALID_UNIT",
                        f"Nguyên liệu mới '{raw_name}' (dòng {first_index}): "
                        "Thiếu hoặc sai đơn vị chuẩn (maDonViChuan / donViChuan).",
                    )
                price_unit_id = pick("maDonViTinhGia")
                if price_unit_id is None:
                    label = pick("donViTinhGia")
                    price_unit_id = units.get(str(label).strip().casefold()) if label else None
                if price_unit_id is None:
                    price_unit_id = standard_id
                raw_price = pick("giaThamChieu")
                if raw_price is None:
                    raise AuthError(
                        422,
                        "INVALID_PRICE",
                        f"Nguyên liệu mới '{raw_name}' (dòng {first_index}): "
                        "Thiếu giaThamChieu.",
                    )
                try:
                    price = Decimal(str(raw_price).strip().replace(",", ""))
                except InvalidOperation:
                    raise AuthError(
                        422,
                        "INVALID_PRICE",
                        f"Nguyên liệu mới '{raw_name}' (dòng {first_index}): "
                        "giaThamChieu không hợp lệ.",
                    ) from None
                if not price.is_finite() or price <= 0:
                    raise AuthError(
                        422,
                        "INVALID_PRICE",
                        f"Nguyên liệu mới '{raw_name}' (dòng {first_index}): "
                        "giaThamChieu phải lớn hơn 0.",
                    )
                price = price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                if not price.is_finite() or price >= Decimal("10000000000000000"):
                    raise AuthError(
                        422,
                        "INVALID_PRICE",
                        f"Nguyên liệu mới '{raw_name}' (dòng {first_index}): "
                        "giaThamChieu vượt giới hạn lưu trữ.",
                    )

                factors = []
                for row_index, row in indexed_rows:
                    unit_id = row.get("quyDoi_maDonVi")
                    label = row.get("quyDoi_kyHieu")
                    if unit_id is None and label and label.strip():
                        unit_id = units.get(label.strip().casefold())
                        if unit_id is None:
                            raise AuthError(
                                422,
                                "INVALID_UNIT",
                                f"Dòng {row_index} ('{raw_name}'): Không tìm thấy "
                                f"đơn vị quy đổi '{label.strip()}'.",
                            )
                    raw_factor = row.get("quyDoi_heSo")
                    if unit_id is None and raw_factor is not None and str(raw_factor).strip():
                        raise AuthError(
                            422,
                            "INVALID_UNIT",
                            f"Dòng {row_index} ('{raw_name}'): Có hệ số quy đổi "
                            "nhưng thiếu đơn vị quy đổi.",
                        )
                    if unit_id is None:
                        continue
                    if raw_factor is None or not str(raw_factor).strip():
                        raise AuthError(
                            422,
                            "INVALID_CONVERSION",
                            f"Dòng {row_index} ('{raw_name}'): Thiếu quyDoi_heSo.",
                        )
                    try:
                        factor_value = Decimal(
                            str(raw_factor).strip().replace(",", ".")
                        )
                    except InvalidOperation:
                        raise AuthError(
                            422,
                            "INVALID_CONVERSION",
                            f"Dòng {row_index} ('{raw_name}'): quyDoi_heSo không hợp lệ.",
                        ) from None
                    if (
                        not factor_value.is_finite()
                        or factor_value <= 0
                        or factor_value >= Decimal("1000000000000")
                    ):
                        raise AuthError(
                            422,
                            "INVALID_CONVERSION",
                            f"Dòng {row_index} ('{raw_name}'): "
                            "quyDoi_heSo phải lớn hơn 0.",
                        )
                    factors.append(
                        {
                            "maDonVi": int(unit_id),
                            "heSoQuyDoi": factor_value.quantize(
                                Decimal("0.000001"), rounding=ROUND_HALF_UP
                            ),
                        }
                    )
                factor_map, _ = self._normalize_factors(
                    None,
                    {
                        "maDonViChuan": int(standard_id),
                        "maDonViTinhGia": int(price_unit_id),
                        "factors": factors,
                    },
                )
                create_plans.append(
                    {
                        "name_key": name_key,
                        "name": name,
                        "group_id": int(group_id),
                        "standard_id": int(standard_id),
                        "price_unit_id": int(price_unit_id),
                        "price": price,
                        "factors": factor_map,
                        "state": pick("trangThai"),
                    }
                )

            next_sequence = None
            if create_plans:
                next_sequence = self._sequence_value(sequence_snapshot, "mã nguyên liệu")
                highest_code = max(
                    (
                        int(identity[2:])
                        for identity in current_by_id
                        if isinstance(identity, str)
                        and identity.startswith("NL")
                        and identity[2:].isdigit()
                    ),
                    default=0,
                )
                if next_sequence <= highest_code:
                    raise AuthError(
                        503,
                        "FIRESTORE_SEQUENCE_COLLISION",
                        "Bộ đếm mã nguyên liệu không vượt mã đã staging; thao tác đã được dừng.",
                    )
                if next_sequence + len(create_plans) - 1 > 9223372036854775807:
                    raise AuthError(
                        503, "FIRESTORE_SEQUENCE_INVALID", "Bộ đếm mã nguyên liệu vượt BIGINT."
                    )
                for offset, plan in enumerate(create_plans):
                    identity = f"NL{next_sequence + offset}"
                    if identity in current_by_id:
                        raise AuthError(
                            503,
                            "FIRESTORE_SEQUENCE_COLLISION",
                            "Bộ đếm mã nguyên liệu trùng dữ liệu hiện có; thao tác đã được dừng.",
                        )
                    plan["identity"] = identity
                    plan["updated"] = {
                        "maNguyenLieu": identity,
                        "tenNguyenLieu": plan["name"],
                        "maNhom": plan["group_id"],
                        "maDonViChuan": plan["standard_id"],
                        "maDonViTinhGia": plan["price_unit_id"],
                        "giaThamChieu": f"{plan['price']:.2f}",
                        "trangThai": (
                            "NGUNG_SU_DUNG"
                            if plan["state"] == "NGUNG_SU_DUNG"
                            else "DANG_SU_DUNG"
                        ),
                        "maDeXuatNguon": None,
                        "nhomThayThe": None,
                        "duongDanAnh": None,
                        "donViQuyDoi": [
                            {
                                "maDonVi": unit_id,
                                "heSoQuyDoi": (
                                    f"{factor.quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP):.6f}"
                                ),
                            }
                            for unit_id, factor in sorted(plan["factors"].items())
                        ],
                    }

            affected = updates + create_plans
            if len(affected) + 2 + (1 if create_plans else 0) > 500:
                raise AuthError(
                    503,
                    "BULK_IMPORT_LIMIT",
                    "Số nguyên liệu vượt giới hạn cập nhật an toàn của Firestore.",
                )

            ingredient_refs = {
                plan["identity"]: ingredient_collection.document(plan["identity"])
                for plan in affected
            }
            group_ids = {
                plan["updated"]["maNhom"]
                for plan in updates
                if "maNhom" in plan["updated"]
            } | {plan["group_id"] for plan in create_plans}
            unit_ids = {
                plan["updated"][key]
                for plan in updates
                for key in ("maDonViChuan", "maDonViTinhGia")
                if key in plan["updated"]
            } | {
                unit_id for plan in create_plans for unit_id in plan["factors"]
            }
            unit_ids.update(
                plan["updated"]["maDonViChuan"] for plan in create_plans
            )
            group_refs = {
                identity: self.client.collection("ingredient_groups").document(str(identity))
                for identity in group_ids
            }
            unit_refs = {
                identity: self.client.collection("units").document(str(identity))
                for identity in unit_ids
            }
            ingredient_snapshots = {
                identity: transaction_snapshot(transaction, reference)
                for identity, reference in ingredient_refs.items()
            }
            group_snapshots = {
                identity: transaction_snapshot(transaction, reference)
                for identity, reference in group_refs.items()
            }
            unit_snapshots = {
                identity: transaction_snapshot(transaction, reference)
                for identity, reference in unit_refs.items()
            }
            if any(not snapshot.exists for snapshot in group_snapshots.values()) or any(
                not snapshot.exists for snapshot in unit_snapshots.values()
            ):
                raise AuthError(
                    422, "INVALID_CATALOG_REFERENCE", "Nhóm hoặc đơn vị không hợp lệ."
                )
            for plan in updates:
                if not ingredient_snapshots[plan["identity"]].exists:
                    raise AuthError(
                        503,
                        "CATALOG_INCONSISTENT",
                        "Danh mục nguyên liệu chưa đồng bộ đầy đủ.",
                    )
            if any(
                snapshot.exists
                for plan in create_plans
                if (snapshot := ingredient_snapshots[plan["identity"]])
            ):
                raise AuthError(
                    503,
                    "FIRESTORE_SEQUENCE_COLLISION",
                    "Bộ đếm mã nguyên liệu trùng dữ liệu hiện có; thao tác đã được dừng.",
                )

            planned_names = set()
            for plan in create_plans:
                name_key = self._validate_name(plan["name"])
                duplicate = next(
                    (
                        row
                        for row in ingredients
                        if row.get("trangThai") != "RIENG_TU"
                        and self._validate_name(row.get("tenNguyenLieu", "")) == name_key
                    ),
                    None,
                )
                if duplicate or name_key in planned_names:
                    raise AuthError(
                        409,
                        "DUPLICATE_INGREDIENT",
                        f"Nguyên liệu này đã tồn tại trong danh mục: "
                        f"{(duplicate or {}).get('maNguyenLieu', 'trong tệp')}.",
                    )
                planned_names.add(name_key)

            changed = {
                plan["identity"]: plan["updated"]
                for plan in affected
            }
            for identity, updated in changed.items():
                ingredients = [
                    updated if row.get("maNguyenLieu") == identity else row
                    for row in ingredients
                ]
                if identity not in current_by_id:
                    ingredients.append(updated)
                transaction.set(ingredient_refs[identity], updated)
                profile_index = self._replace_index_rows(
                    profile_index,
                    "maNguyenLieu",
                    {
                        "maNguyenLieu": identity,
                        "tenNguyenLieu": updated["tenNguyenLieu"],
                        "trangThai": updated["trangThai"],
                    },
                )
            catalog["ingredients"] = ingredients
            if len(json.dumps(catalog, ensure_ascii=False).encode("utf-8")) > 900_000:
                raise AuthError(
                    503, "CATALOG_INDEX_TOO_LARGE", "Danh mục vượt giới hạn lưu trữ an toàn."
                )
            if len(json.dumps(profile_index, ensure_ascii=False).encode("utf-8")) > 900_000:
                raise AuthError(
                    503, "CATALOG_INDEX_TOO_LARGE", "Chỉ mục danh mục vượt giới hạn an toàn."
                )
            transaction.set(catalog_ref, catalog)
            transaction.set(profile_ref, profile_index)
            if create_plans:
                transaction.set(
                    sequence_ref, {"next_id": next_sequence + len(create_plans)}
                )
            updated_count = len(updates)
            created_count = len(create_plans)
            if created_count and updated_count:
                message = (
                    f"Đã thêm {created_count} nguyên liệu mới, cập nhật {updated_count} "
                    f"nguyên liệu (bỏ qua {skipped} dòng)."
                )
            elif created_count:
                message = f"Đã thêm {created_count} nguyên liệu mới vào kho."
            else:
                message = (
                    f"Đã cập nhật {updated_count} nguyên liệu "
                    f"(bỏ qua {skipped} dòng)."
                )
            return {
                "updated": updated_count,
                "created": created_count,
                "skipped": skipped,
                "message": message,
            }

        return persist(self.client.transaction())

    def list_price_reports(self, state=None):
        reports = [
            snapshot.to_dict()
            for snapshot in self.client.collection("legacy_BaoGiaThiTruong").stream()
        ]
        reports = [
            row
            for row in reports
            if state is None or row.get("trangThai") == state
        ]
        reports.sort(key=lambda row: row["maBaoGia"], reverse=True)

        catalog_snapshot = (
            self.client.collection("catalog_detail_index").document("current").get()
        )
        if not catalog_snapshot.exists:
            raise AuthError(
                503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh sách báo giá."
            )
        ingredients = {
            row["maNguyenLieu"]: row
            for row in catalog_snapshot.to_dict().get("ingredients", [])
        }
        items = []
        account_names = {}
        unit_labels = {}
        for row in reports[:100]:
            ingredient = ingredients.get(row["maNguyenLieu"])
            if ingredient is None:
                raise AuthError(
                    503,
                    "CATALOG_INCONSISTENT",
                    "Báo giá tham chiếu đến nguyên liệu chưa được đồng bộ.",
                )
            account_id = row["maTaiKhoan"]
            if account_id not in account_names:
                account = (
                    self.client.collection("accounts")
                    .document(str(account_id))
                    .get()
                    .to_dict()
                )
                if account is None:
                    raise AuthError(
                        503,
                        "CATALOG_INCONSISTENT",
                        "Người gửi báo giá chưa được đồng bộ đầy đủ.",
                    )
                account_names[account_id] = (account or {}).get("hoTen")
            unit_id = ingredient.get("maDonViTinhGia")
            if unit_id not in unit_labels:
                unit = (
                    self.client.collection("units")
                    .document(str(unit_id))
                    .get()
                    .to_dict()
                    if unit_id is not None
                    else None
                )
                if unit is None:
                    raise AuthError(
                        503,
                        "CATALOG_INCONSISTENT",
                        "Đơn vị tính giá chưa được đồng bộ đầy đủ.",
                    )
                unit_labels[unit_id] = (unit or {}).get("kyHieu")
            items.append(
                {
                    "maBaoGia": row["maBaoGia"],
                    "maNguyenLieu": row["maNguyenLieu"],
                    "tenNguyenLieu": ingredient["tenNguyenLieu"],
                    "giaHienTai": (
                        str(ingredient["giaThamChieu"])
                        if ingredient.get("giaThamChieu") is not None
                        else None
                    ),
                    "donViTinhGia": unit_labels[unit_id],
                    "giaDeXuat": str(row["giaDeXuat"]),
                    "khuVuc": row.get("khuVuc"),
                    "ghiChu": row.get("ghiChu"),
                    "trangThai": row["trangThai"],
                    "nguoiGui": account_names[account_id],
                    "ngayTao": self._sql_datetime(row["ngayTao"]),
                }
            )
        return {"items": items}

    def review_price_report(self, admin_id, report_id, accept):
        report_ref = self.client.collection("legacy_BaoGiaThiTruong").document(
            legacy_document_id(report_id)
        )
        if not accept:
            @firestore.transactional
            def reject(transaction):
                report_snapshot = transaction_snapshot(transaction, report_ref)
                if (
                    not report_snapshot.exists
                    or report_snapshot.to_dict().get("trangThai") != "CHO_DUYET"
                ):
                    raise AuthError(
                        404, "REPORT_NOT_FOUND", "Không tìm thấy báo giá đang chờ duyệt."
                    )
                report = report_snapshot.to_dict()
                now = DichVuXacThuc.gio_utc()
                transaction.set(
                    report_ref,
                    {
                        **report,
                        "trangThai": "TU_CHOI",
                        "maNguoiDuyet": admin_id,
                        "ngayDuyet": now.isoformat(),
                    },
                )
                return {
                    "maBaoGia": report_id,
                    "trangThai": "TU_CHOI",
                    "message": "Đã từ chối báo giá.",
                }

            return reject(self.client.transaction())

        catalog_ref = self.client.collection("catalog_detail_index").document("current")
        sequence_ref = self.client.collection("migration_meta").document(
            "ingredient_price_history_sequence"
        )

        @firestore.transactional
        def approve(transaction):
            report_snapshot = transaction_snapshot(transaction, report_ref)
            catalog_snapshot = transaction_snapshot(transaction, catalog_ref)
            sequence_snapshot = transaction_snapshot(transaction, sequence_ref)
            if (
                not report_snapshot.exists
                or report_snapshot.to_dict().get("trangThai") != "CHO_DUYET"
            ):
                raise AuthError(
                    404, "REPORT_NOT_FOUND", "Không tìm thấy báo giá đang chờ duyệt."
                )
            if not catalog_snapshot.exists:
                raise AuthError(
                    503, "CATALOG_UNAVAILABLE", "Chưa thể cập nhật giá nguyên liệu."
                )
            report = report_snapshot.to_dict()
            catalog = catalog_snapshot.to_dict()
            ingredient_id = report["maNguyenLieu"]
            ingredient_ref = self.client.collection("ingredients").document(ingredient_id)
            ingredient_snapshot = transaction_snapshot(transaction, ingredient_ref)
            history_id = self._sequence_value(
                sequence_snapshot, "lịch sử giá nguyên liệu"
            )
            history_ref = self.client.collection("legacy_LichSuGiaNguyenLieu").document(
                legacy_document_id(history_id)
            )
            history_snapshot = transaction_snapshot(transaction, history_ref)
            if not ingredient_snapshot.exists:
                raise AuthError(
                    503,
                    "CATALOG_INCONSISTENT",
                    "Nguyên liệu báo giá chưa được đồng bộ đầy đủ.",
                )
            if history_snapshot.exists:
                raise AuthError(
                    503,
                    "FIRESTORE_SEQUENCE_COLLISION",
                    "Bộ đếm lịch sử giá trùng dữ liệu hiện có; thao tác đã được dừng.",
                )
            ingredients = list(catalog.get("ingredients", []))
            ingredient = next(
                (row for row in ingredients if row.get("maNguyenLieu") == ingredient_id),
                None,
            )
            if ingredient is None:
                raise AuthError(
                    503,
                    "CATALOG_INCONSISTENT",
                    "Nguyên liệu báo giá chưa có trong chỉ mục danh mục.",
                )
            old_price = (
                Decimal(str(ingredient["giaThamChieu"]))
                if ingredient.get("giaThamChieu") is not None
                else None
            )
            new_price = Decimal(str(report["giaDeXuat"]))
            if new_price < 0 or new_price >= Decimal("10000000000000000"):
                raise AuthError(
                    503, "CATALOG_INCONSISTENT", "Giá báo cáo không hợp lệ."
                )
            updated_ingredient = dict(ingredient, giaThamChieu=f"{new_price:.2f}")
            catalog["ingredients"] = [
                updated_ingredient if row.get("maNguyenLieu") == ingredient_id else row
                for row in ingredients
            ]
            if len(json.dumps(catalog, ensure_ascii=False).encode("utf-8")) > 900_000:
                raise AuthError(
                    503, "CATALOG_INDEX_TOO_LARGE", "Danh mục vượt giới hạn lưu trữ an toàn."
                )
            now = DichVuXacThuc.gio_utc()
            reason = f"Duyệt báo giá chợ #{report_id}" + (
                f" ({report['khuVuc']})" if report.get("khuVuc") else ""
            )
            transaction.set(
                report_ref,
                {
                    **report,
                    "trangThai": "DA_DUYET",
                    "maNguoiDuyet": admin_id,
                    "ngayDuyet": now.isoformat(),
                },
            )
            transaction.set(ingredient_ref, updated_ingredient)
            transaction.set(catalog_ref, catalog)
            transaction.set(
                history_ref,
                {
                    "maLichSu": history_id,
                    "maNguyenLieu": ingredient_id,
                    "giaCu": f"{old_price:.2f}" if old_price is not None else None,
                    "giaMoi": f"{new_price:.2f}",
                    "maNguoiSua": admin_id,
                    "lyDo": reason[:200],
                    "ngayCapNhat": now.isoformat(),
                },
            )
            transaction.set(sequence_ref, {"next_id": history_id + 1})
            return {
                "maBaoGia": report_id,
                "trangThai": "DA_DUYET",
                "message": "Đã duyệt báo giá và cập nhật giá tham chiếu hệ thống!",
            }

        return approve(self.client.transaction())
