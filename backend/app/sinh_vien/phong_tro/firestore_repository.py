"""Firestore repository for the roommate workspace."""
# ruff: noqa: E701, E702, E501

import secrets
from decimal import Decimal

from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.sinh_vien.phong_tro.dich_vu import DichVuPhongTro
from backend.app.sinh_vien.thuc_don.dich_vu import DichVuThucDon


class FirestoreRoomRepository:
    def __init__(self, client):
        self.client = client

    def _room(self, account_id):
        rooms = (
            self.client.collection("rooms")
            .where(filter=FieldFilter("memberIds", "array_contains", account_id))
            .stream()
        )
        return next((x for x in rooms), None)

    def _view(self, account_id):
        snap = self._room(account_id)
        if snap is None:
            return {"room": None}
        room = snap.to_dict()
        rid = snap.id
        members = []
        for uid in room.get("memberIds", []):
            account = self.client.collection("accounts").document(str(uid)).get().to_dict() or {}
            members.append(
                {
                    "maTaiKhoan": uid,
                    "hoTen": account.get("hoTen") or account.get("name") or f"Tài khoản {uid}",
                    "email": account.get("email"),
                    "laTruongPhong": uid == room.get("maTruongPhong"),
                }
            )
        expenses = [
            x.to_dict()
            for x in self.client.collection("rooms").document(rid).collection("expenses").stream()
        ]
        expenses.sort(key=lambda x: x.get("ngayChi", ""), reverse=True)
        for e in expenses:
            e["soTien"] = int(Decimal(str(e.get("soTien", 0))))
            e["tenNguoiChi"] = next(
                (m["hoTen"] for m in members if m["maTaiKhoan"] == e.get("maNguoiChi")), ""
            )
            e["coTheXoa"] = (
                e.get("maNguoiChi") == account_id or room.get("maTruongPhong") == account_id
            )
        category_totals = {}
        for expense in expenses:
            category = expense.get("danhMuc") or "AN_UONG"
            category_totals[category] = category_totals.get(category, 0) + expense["soTien"]
        return {
            "room": {
                "maPhong": rid,
                "tenPhong": room.get("tenPhong"),
                "maMoi": room.get("maMoi"),
                "maTruongPhong": room.get("maTruongPhong"),
                "laTruongPhong": room.get("maTruongPhong") == account_id,
                "members": members,
                "expenses": expenses,
                "categoryTotals": category_totals,
                "settlement": DichVuPhongTro.tinh_quyet_toan(members, expenses),
                "sharedMenu": None,
            }
        }

    def get(self, account_id):
        return self._view(account_id)

    def create(self, account_id, name):
        if self._room(account_id):
            raise AuthError(
                409, "ALREADY_IN_ROOM", "Bạn đang ở trong một phòng trọ. Hãy rời phòng cũ trước."
            )
        code = secrets.token_hex(4).upper()
        rid = f"room-{account_id}-{secrets.token_hex(5)}"
        self.client.collection("rooms").document(rid).set(
            {
                "maPhong": rid,
                "tenPhong": name.strip()[:120],
                "maMoi": code,
                "maTruongPhong": account_id,
                "memberIds": [account_id],
            }
        )
        result = self._view(account_id)
        result["message"] = f"Đã tạo phòng '{name.strip()[:120]}'! Mã mời: {code}"
        return result

    def join(self, account_id, code):
        if self._room(account_id):
            raise AuthError(
                409, "ALREADY_IN_ROOM", "Bạn đang ở trong một phòng trọ. Hãy rời phòng cũ trước."
            )
        rows = (
            self.client.collection("rooms")
            .where(filter=FieldFilter("maMoi", "==", code.strip().upper()))
            .stream()
        )
        snap = next(iter(rows), None)
        if snap is None:
            raise AuthError(404, "ROOM_NOT_FOUND", "Không tìm thấy phòng với mã mời này.")
        room = snap.to_dict()
        members = room.get("memberIds", [])
        members.append(account_id)
        snap.reference.set({"memberIds": members}, merge=True)
        result = self._view(account_id)
        result["message"] = f"Đã tham gia phòng '{room.get('tenPhong')}'!"
        return result

    def leave(self, account_id):
        snap = self._room(account_id)
        if snap is None:
            raise AuthError(404, "NOT_IN_ROOM", "Bạn chưa tham gia phòng trọ nào.")
        room = snap.to_dict()
        members = [x for x in room.get("memberIds", []) if x != account_id]
        expenses = list(snap.reference.collection("expenses").stream())
        if members and any(row.to_dict().get("maNguoiChi") == account_id for row in expenses):
            raise AuthError(409, "UNSETTLED_ROOM_EXPENSES", "Bạn đang có khoản chi chung trong phòng. Vui lòng xóa hoặc tất toán trước khi rời phòng.")
        if not members:
            snap.reference.delete()
        elif room.get("maTruongPhong") == account_id:
            snap.reference.set({"memberIds": members, "maTruongPhong": members[0]}, merge=True)
        else:
            snap.reference.set({"memberIds": members}, merge=True)
        return {"room": None, "message": "Đã rời khỏi phòng trọ."}

    def add_expense(self, account_id, description, amount, category):
        snap = self._room(account_id)
        if snap is None:
            raise AuthError(404, "NOT_IN_ROOM", "Bạn chưa tham gia phòng trọ nào.")
        ref = snap.reference.collection("expenses").document(secrets.token_hex(8))
        ref.set(
            {
                "maChiTieu": ref.id,
                "maNguoiChi": account_id,
                "moTa": description.strip()[:200],
                "soTien": str(amount),
                "danhMuc": category,
                "ngayChi": __import__("datetime").date.today().isoformat(),
            }
        )
        result = self._view(account_id)
        result["message"] = "Đã ghi khoản chi tiêu chung!"
        return result

    def delete_expense(self, account_id, expense_id):
        snap = self._room(account_id)
        if snap is None:
            raise AuthError(404, "NOT_IN_ROOM", "Bạn chưa tham gia phòng trọ nào.")
        ref = snap.reference.collection("expenses").document(str(expense_id))
        row = ref.get()
        if not row.exists:
            raise AuthError(404, "EXPENSE_NOT_FOUND", "Không tìm thấy khoản chi tiêu.")
        data = row.to_dict()
        if (
            data.get("maNguoiChi") != account_id
            and snap.to_dict().get("maTruongPhong") != account_id
        ):
            raise AuthError(403, "FORBIDDEN", "Bạn không có quyền xóa khoản chi này.")
        ref.delete()
        result = self._view(account_id)
        result["message"] = "Đã xóa khoản chi tiêu."
        return result

    def shopping(self, account_id):
        view = self._view(account_id)
        room = view.get("room")
        if not room:
            raise AuthError(404, "NOT_IN_ROOM", "Bạn chưa tham gia phòng trọ nào.")
        from backend.app.sinh_vien.di_cho.firestore_repository import FirestoreShoppingRepository
        menus = [x.to_dict() for x in self.client.collection("menus").where(filter=FieldFilter("maTaiKhoan", "==", room["maTruongPhong"])).stream()]
        monday = DichVuThucDon.dau_tuan().isoformat()
        menus = [menu for menu in menus if menu.get("ngayBatDauTuan", "") >= monday]
        menus.sort(key=lambda x: x.get("ngayBatDauTuan", ""))
        batch = None
        if menus:
            menu = menus[0]
            ids = {meal.get("maDotMua") for meal in menu.get("buaAn", []) if meal.get("maDotMua") is not None}
            batches = [x.to_dict() for x in self.client.collection("shopping_batches").stream() if x.to_dict().get("maDotMua") in ids]
            batches.sort(key=lambda row: row["maDotMua"], reverse=True)
            if batches:
                batch = FirestoreShoppingRepository(self.client).detail(room["maTruongPhong"], batches[0]["maDotMua"])
        result = {"roomName": room["tenPhong"], "batch": batch}
        if batch is not None:
            result["weekStart"] = menus[0]["ngayBatDauTuan"]
        return result

    def toggle_shopping(self, account_id, batch_id, ingredient_id, bought, pantry):
        snap = self._room(account_id)
        if snap is None:
            raise AuthError(404, "NOT_IN_ROOM", "Bạn chưa tham gia phòng trọ nào.")
        from backend.app.sinh_vien.di_cho.firestore_repository import FirestoreShoppingRepository
        leader_id = snap.to_dict().get("maTruongPhong")
        active = self.shopping(account_id).get("batch")
        if not active or active.get("maDotMua") != batch_id:
            raise AuthError(403, "ROOM_BATCH_FORBIDDEN", "Chỉ có thể cập nhật đợt đi chợ hiện tại đang chia sẻ của phòng.")
        return FirestoreShoppingRepository(self.client).update_ingredient(
            leader_id, batch_id, ingredient_id, bought, pantry, False
        )
