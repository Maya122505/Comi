"""Firestore persistence for AI chat history and memories."""

from google.cloud import firestore
from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.firebase import legacy_document_id
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError, DichVuXacThuc


class FirestoreAiRepository:
    def __init__(self, client):
        self.client = client

    def _rows(self, collection, account_id):
        return [snapshot.to_dict() for snapshot in self.client.collection(collection).where(
            filter=FieldFilter("maTaiKhoan", "==", account_id)
        ).stream()]

    def _append(self, collection_name, id_field, values):
        collection = self.client.collection(collection_name)
        sequence = self.client.collection("migration_meta").document(collection_name + "_sequence")
        initial = 1
        if not sequence.get().exists:
            initial = max((row.to_dict().get(id_field, 0) for row in collection.stream()), default=0) + 1

        @firestore.transactional
        def commit(txn):
            snapshot = sequence.get(transaction=txn)
            first = snapshot.to_dict()["next_id"] if snapshot.exists else initial
            refs = [collection.document(legacy_document_id(first + offset)) for offset in range(len(values))]
            if any(ref.get(transaction=txn).exists for ref in refs):
                raise AuthError(409, "AI_SEQUENCE_CONFLICT", "Vui lòng thử lại thao tác lưu hội thoại.")
            for offset, (ref, value) in enumerate(zip(refs, values, strict=True)):
                txn.set(ref, {id_field: first + offset, **value})
            txn.set(sequence, {"next_id": first + len(values)})
            return first

        return commit(self.client.transaction())

    def history(self, account_id):
        messages = sorted(
            self._rows("legacy_LichSuTroLyAI", account_id),
            key=lambda row: row.get("maTinNhan", 0),
        )[-30:]
        memories = sorted(
            self._rows("legacy_GhiNhoTroLyAI", account_id),
            key=lambda row: row.get("maGhiNho", 0),
        )[-15:]
        return {
            "messages": [
                {"id": row["maTinNhan"], "role": row["vaiTro"], "content": row["noiDung"],
                 "mode": row.get("cheDo"), "createdAt": row.get("ngayTao")}
                for row in messages
            ],
            "memories": [{"maGhiNho": row["maGhiNho"], "noiDung": row["noiDung"]}
                         for row in reversed(memories)],
            "memoryAvailable": True,
        }

    def clear_history(self, account_id):
        rows = self._rows("legacy_LichSuTroLyAI", account_id)
        batch = self.client.batch()
        for row in rows:
            batch.delete(self.client.collection("legacy_LichSuTroLyAI").document(
                legacy_document_id(row["maTinNhan"])
            ))
        batch.commit()
        return {"cleared": True, "memoryAvailable": True}

    def add_memory(self, account_id, content):
        value = " ".join((content or "").strip().split())
        if not value:
            raise AuthError(422, "EMPTY_MEMORY", "Nội dung ghi nhớ không được để trống.")
        value = value[:300]
        memory_id = self._append("legacy_GhiNhoTroLyAI", "maGhiNho", [{
            "maTaiKhoan": account_id, "noiDung": value,
            "ngayTao": DichVuXacThuc.gio_utc().isoformat(),
        }])
        return {"memory": {"maGhiNho": memory_id, "noiDung": value},
                "memoryAvailable": True}

    def delete_memory(self, account_id, memory_id):
        ref = self.client.collection("legacy_GhiNhoTroLyAI").document(legacy_document_id(memory_id))
        snapshot = ref.get()
        row = snapshot.to_dict() if snapshot.exists else None
        if row is None or row.get("maTaiKhoan") != account_id:
            return {"deleted": False, "memories": [], "memoryAvailable": True}
        ref.delete()
        return {"deleted": True, "memories": self.history(account_id)["memories"],
                "memoryAvailable": True}

    def save_turn(self, account_id, user_content, assistant_content, mode="local"):
        now = DichVuXacThuc.gio_utc().isoformat()
        self._append("legacy_LichSuTroLyAI", "maTinNhan", [{
            "maTaiKhoan": account_id, "vaiTro": "user",
            "noiDung": user_content[:2000], "cheDo": None, "ngayTao": now,
        }, {
            "maTaiKhoan": account_id, "vaiTro": "assistant",
            "noiDung": assistant_content[:2000], "cheDo": mode[:16], "ngayTao": now,
        }])

    def gemini_context(self, account_id):
        from backend.app.sinh_vien.ho_so.firestore_repository import FirestoreProfileRepository
        from backend.app.sinh_vien.kho_nguyen_lieu.firestore_repository import (
            FirestorePantryRepository,
        )
        from backend.app.sinh_vien.thong_ke.firestore_repository import (
            FirestoreStatisticsRepository,
        )
        from backend.app.sinh_vien.thuc_don.dich_vu import DichVuThucDon
        from backend.app.sinh_vien.thuc_don.firestore_repository import FirestoreMenuRepository

        start = DichVuThucDon.dau_tuan()
        return {
            "homNay": DichVuXacThuc.gio_utc().isoformat()[:10],
            "hoSo": FirestoreProfileRepository(self.client).read(account_id),
            "tuLanh": FirestorePantryRepository(self.client).list(account_id),
            "thucDonTuan": FirestoreMenuRepository(self.client).week(account_id, start),
            "thongKeTuan": FirestoreStatisticsRepository(self.client).week(account_id, start),
            "ghiNho": self.history(account_id)["memories"],
        }

    def local_answer(self, account_id, message):
        """Quota-safe deterministic response using Firestore pantry/catalog data."""
        from backend.app.sinh_vien.kho_nguyen_lieu.firestore_repository import (
            FirestorePantryRepository,
        )
        pantry = FirestorePantryRepository(self.client)
        text = message.lower()
        if "ngân sách" in text or "ngan sach" in text:
            from backend.app.sinh_vien.ho_so.firestore_repository import FirestoreProfileRepository
            profile = FirestoreProfileRepository(self.client).read(account_id)
            budget = profile.get("nganSachTuan")
            reply = f"Ngân sách tuần hiện tại của bạn là {budget}đ." if budget else "Bạn chưa thiết lập ngân sách tuần trong Hồ sơ."
            return reply, ["Mở Cấu hình", "Xem thống kê"]
        if "sức khỏe" in text or "suc khoe" in text or "cân nặng" in text or "can nang" in text:
            from backend.app.sinh_vien.thong_ke.firestore_repository import (
                FirestoreStatisticsRepository,
            )
            health = FirestoreStatisticsRepository(self.client).health(account_id)
            weight = health.get("latestWeight")
            water = health.get("todayWater", 0)
            reply = f"Hôm nay bạn đã ghi {water}/{health.get('waterTarget', 8)} ly nước"
            if weight is not None:
                reply += f"; cân nặng gần nhất {weight}kg"
            reply += "."
            return reply, ["Mở theo dõi sức khỏe", "Mở Cấu hình"]
        if "huy hiệu" in text or "huy hieu" in text or "chuỗi" in text or "chuoi" in text or "thành tích" in text:
            from backend.app.sinh_vien.thong_ke.firestore_repository import (
                FirestoreStatisticsRepository,
            )
            result = FirestoreStatisticsRepository(self.client).gamification(account_id)
            unlocked = [item["title"] for item in result.get("badges", []) if item.get("unlocked")]
            reply = f"Bạn đang có chuỗi {result.get('streakDays', 0)} ngày và đã nấu {result.get('cookedMealsTotal', 0)} bữa."
            if unlocked:
                reply += " Huy hiệu đã mở: " + ", ".join(unlocked[:5]) + "."
            return reply, ["Mở thành tích", "Xem thống kê"]
        if "ghi nhớ" in text or "ghi nho" in text or "nhớ gì" in text or "nho gi" in text:
            memories = self.history(account_id).get("memories", [])
            if memories:
                reply = "Mình đang ghi nhớ: " + "; ".join(item["noiDung"] for item in memories[:8]) + "."
            else:
                reply = "Hiện mình chưa có ghi nhớ nào về bạn."
            return reply, ["Ghi nhớ điều mới", "Gợi ý món"]
        if "thực đơn" in text or "thuc don" in text or "tuần này" in text or "tuan nay" in text:
            from backend.app.sinh_vien.thuc_don.dich_vu import DichVuThucDon
            from backend.app.sinh_vien.thuc_don.firestore_repository import FirestoreMenuRepository
            week = FirestoreMenuRepository(self.client).week(account_id, DichVuThucDon.dau_tuan())
            meals = [meal for day in week.get("days", []) for meal in day.get("meals", [])]
            dishes = [dish.get("tenMon") for meal in meals for dish in meal.get("dishes", []) if dish.get("tenMon")]
            reply = "Tuần này chưa có thực đơn được xác nhận." if not dishes else "Thực đơn tuần này có: " + ", ".join(dishes[:8]) + "."
            return reply, ["Mở thực đơn tuần", "Lập thực đơn"]
        if "thống kê" in text or "thong ke" in text or "chi tiêu" in text or "chi tieu" in text:
            from backend.app.sinh_vien.thong_ke.firestore_repository import (
                FirestoreStatisticsRepository,
            )
            from backend.app.sinh_vien.thuc_don.dich_vu import DichVuThucDon
            if "tháng" in text or "thang" in text:
                month_result = FirestoreStatisticsRepository(self.client).month(account_id)
                total = month_result.get("tongThucChi") or "0"
                reply = f"Tháng này thực chi đã ghi nhận là {total}đ; có {len(month_result.get('batches', []))} đợt mua đã ghi nhận."
                return reply, ["Mở thống kê", "Xem chi tiêu sinh hoạt"]
            start = DichVuThucDon.dau_tuan()
            result = FirestoreStatisticsRepository(self.client).week(account_id, start)
            cooked = result.get("cookedMeals", 0)
            spent = result.get("tongThucChi") or "0"
            reply = f"Tuần này bạn đã nấu {cooked} bữa; thực chi đã ghi nhận là {spent}đ."
            return reply, ["Mở thống kê", "Xem thực đơn tuần"]
        if any(key in text for key in ("tủ lạnh", "tu lanh", "nguyên liệu")):
            items = pantry.list(account_id)
            if not items:
                reply = "Tủ lạnh của bạn hiện chưa có nguyên liệu nào. Bạn có thể mở Tủ lạnh để thêm nguyên liệu."
            else:
                names = ", ".join(item["tenNguyenLieu"] for item in items[:8])
                reply = f"Tủ lạnh hiện có {len(items)} nguyên liệu: {names}."
            return reply, ["Gợi ý món từ tủ lạnh", "Mở Tủ lạnh"]
        if any(key in text for key in ("gợi ý", "goi y", "nấu gì", "an gi", "ăn gì")):
            result = pantry.suggestions(account_id)
            names = [item.get("tenMon") for item in result.get("readyNow", []) if item.get("tenMon")]
            reply = ("Bạn có thể nấu ngay: " + ", ".join(names[:5]) + ".") if names else "Chưa có món nào đủ nguyên liệu trong tủ lạnh; hãy thêm nguyên liệu hoặc xem món thiếu ít nguyên liệu."
            return reply, ["Mở Tủ lạnh", "Lập thực đơn"]
        return "Mình đang dùng dữ liệu Firebase hiện có. Bạn có thể hỏi về tủ lạnh hoặc yêu cầu gợi ý món để mình tra cứu.", ["Gợi ý món từ tủ lạnh", "Mở Tủ lạnh"]
