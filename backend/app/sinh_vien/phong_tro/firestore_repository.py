"""Firestore repository for the roommate workspace."""
# ruff: noqa: E701, E702, E501

import secrets
from decimal import Decimal

from google.cloud import firestore
from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.sinh_vien.phong_tro.dich_vu import DichVuPhongTro
from backend.app.sinh_vien.thuc_don.dich_vu import DichVuThucDon


class FirestoreRoomRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)

    def _room(self, account_id, transaction=None):
        rooms = (
            self.client.collection("rooms")
            .where(filter=FieldFilter("memberIds", "array_contains", account_id))
            .stream(transaction=transaction)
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
        from backend.app.sinh_vien.thuc_don.firestore_repository import FirestoreMenuRepository

        try:
            shared_menu = FirestoreMenuRepository(self.client).week(
                room["maTruongPhong"], DichVuThucDon.dau_tuan()
            )
        except AuthError:
            shared_menu = None
        return {
            "room": {
                "maPhong": room.get("maPhong", rid),
                "tenPhong": room.get("tenPhong"),
                "maMoi": room.get("maMoi"),
                "maTruongPhong": room.get("maTruongPhong"),
                "laTruongPhong": room.get("maTruongPhong") == account_id,
                "members": members,
                "expenses": expenses,
                "categoryTotals": category_totals,
                "settlement": DichVuPhongTro.tinh_quyet_toan(members, expenses),
                "sharedMenu": shared_menu,
            }
        }

    def get(self, account_id):
        return self._view(account_id)

    def create(self, account_id, name):
        clean_name = name.strip()[:120]
        if not clean_name:
            raise AuthError(422, "INVALID_ROOM_NAME", "Vui lòng nhập tên phòng trọ.")
        code = secrets.token_hex(4).upper()
        rooms = self.client.collection("rooms")
        sequence = self.client.collection("migration_meta").document("room_sequence")

        @firestore.transactional
        def save(transaction):
            if self._room(account_id, transaction):
                raise AuthError(
                    409,
                    "ALREADY_IN_ROOM",
                    "Bạn đang ở trong một phòng trọ. Hãy rời phòng cũ trước.",
                )
            counter = sequence.get(transaction=transaction)
            if counter.exists:
                rid = counter.to_dict()["next_id"]
            else:
                rid = (
                    max(
                        (
                            row.to_dict()["maPhong"]
                            for row in rooms.stream(transaction=transaction)
                            if type(row.to_dict().get("maPhong")) is int
                        ),
                        default=0,
                    )
                    + 1
                )
            if type(rid) is not int or rid <= 0:
                raise AuthError(503, "ROOM_SEQUENCE_INVALID", "Chưa thể cấp mã phòng trọ.")
            reference = rooms.document(str(rid))
            if reference.get(transaction=transaction).exists:
                raise AuthError(409, "ROOM_SEQUENCE_CONFLICT", "Vui lòng thử tạo phòng lại.")
            transaction.create(
                reference,
                {
                    "maPhong": rid,
                    "tenPhong": clean_name,
                    "maMoi": code,
                    "maTruongPhong": account_id,
                    "memberIds": [account_id],
                },
            )
            transaction.set(sequence, {"next_id": rid + 1})

        save(self.client.transaction())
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
        clean_description = description.strip()[:200]
        if not clean_description:
            raise AuthError(422, "INVALID_DESCRIPTION", "Vui lòng nhập nội dung chi tiêu.")
        sequence = self.client.collection("migration_meta").document("room_expense_sequence")

        @firestore.transactional
        def save(transaction):
            snap = self._room(account_id, transaction)
            if snap is None:
                raise AuthError(404, "NOT_IN_ROOM", "Bạn chưa tham gia phòng trọ nào.")
            counter = sequence.get(transaction=transaction)
            if counter.exists:
                identity = counter.to_dict()["next_id"]
            else:
                prior = self.client.collection_group("expenses").stream(transaction=transaction)
                identity = (
                    max(
                        (
                            row.to_dict()["maChiTieu"]
                            for row in prior
                            if type(row.to_dict().get("maChiTieu")) is int
                        ),
                        default=0,
                    )
                    + 1
                )
            if type(identity) is not int or identity <= 0:
                raise AuthError(503, "ROOM_EXPENSE_SEQUENCE_INVALID", "Chưa thể cấp mã khoản chi.")
            ref = snap.reference.collection("expenses").document(str(identity))
            if ref.get(transaction=transaction).exists:
                raise AuthError(
                    409, "ROOM_EXPENSE_SEQUENCE_CONFLICT", "Vui lòng thử lưu khoản chi lại."
                )
            transaction.create(
                ref,
                {
                    "maChiTieu": identity,
                    "maNguoiChi": account_id,
                    "moTa": clean_description,
                    "soTien": str(amount),
                    "danhMuc": category,
                    "ngayChi": __import__("datetime").date.today().isoformat(),
                },
            )
            transaction.set(sequence, {"next_id": identity + 1})

        save(self.client.transaction())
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
        snapshot = self._room(account_id)
        if not snapshot:
            raise AuthError(404, "NOT_IN_ROOM", "Bạn chưa tham gia phòng trọ nào.")
        room = snapshot.to_dict()
        from backend.app.sinh_vien.di_cho.firestore_repository import FirestoreShoppingRepository

        menus = [
            x.to_dict()
            for x in self.client.collection("menus")
            .where(filter=FieldFilter("maTaiKhoan", "==", room["maTruongPhong"]))
            .stream()
        ]
        monday = DichVuThucDon.dau_tuan().isoformat()
        menus = [menu for menu in menus if menu.get("ngayBatDauTuan", "") >= monday]
        menus.sort(key=lambda x: x.get("ngayBatDauTuan", ""))
        batch = None
        week_start = None
        for menu in menus:
            batches = [
                x.to_dict()
                for x in self.client.collection("shopping_batches")
                .where(filter=FieldFilter("maThucDon", "==", menu["maThucDon"]))
                .stream()
            ]
            batches.sort(key=lambda row: row["maDotMua"], reverse=True)
            if batches:
                batch = FirestoreShoppingRepository(self.client).detail(
                    room["maTruongPhong"], batches[0]["maDotMua"]
                )
                week_start = menu["ngayBatDauTuan"]
                break
        result = {"roomName": room["tenPhong"], "batch": batch}
        if batch is not None:
            result["weekStart"] = week_start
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
