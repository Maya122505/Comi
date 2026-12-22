"""Firestore access for account notifications and proposal-result notices."""

from google.cloud import firestore
from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.firebase import legacy_document_id, transaction_snapshot
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError, DichVuXacThuc


class FirestoreNotificationRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)
        self.collection = client.collection("legacy_ThongBao")

    def list(self, account_id):
        rows = [
            snapshot.to_dict()
            for snapshot in self.collection.where(
                filter=FieldFilter("maTaiKhoan", "==", account_id)
            ).stream()
        ]
        rows.sort(key=lambda row: row["maThongBao"], reverse=True)
        return [
            {key: row[key] for key in ("maThongBao", "noiDung", "daDoc")}
            for row in rows
        ]

    def mark_read(self, account_id, notification_id):
        reference = self.collection.document(legacy_document_id(notification_id))
        snapshot = reference.get()
        if not snapshot.exists or snapshot.to_dict()["maTaiKhoan"] != account_id:
            raise AuthError(404, "NOTIFICATION_NOT_FOUND", "Không tìm thấy thông báo.")
        reference.update({"daDoc": True})
        return {"maThongBao": notification_id, "daDoc": True}

    def create_proposal_result(self, account_id, proposal_id, content):
        sequence_ref = self.client.collection("migration_meta").document(
            "notification_sequence"
        )
        sequence_snapshot = sequence_ref.get()
        initial_next_id = None
        if not sequence_snapshot.exists:
            existing_ids = []
            for snapshot in self.collection.stream():
                identity = snapshot.to_dict().get("maThongBao")
                if type(identity) is not int or identity <= 0:
                    raise RuntimeError("Invalid existing notification ID")
                existing_ids.append(identity)
            initial_next_id = max(existing_ids, default=0) + 1

        @firestore.transactional
        def save(transaction):
            current = transaction_snapshot(transaction, sequence_ref)
            if current.exists:
                notification_id = current.to_dict().get("next_id")
                if type(notification_id) is not int or notification_id <= 0:
                    raise RuntimeError("Invalid notification sequence")
            else:
                notification_id = initial_next_id
                if type(notification_id) is not int or notification_id <= 0:
                    raise RuntimeError("Notification sequence was removed during allocation")

            notification_ref = self.collection.document(legacy_document_id(notification_id))
            if transaction_snapshot(transaction, notification_ref).exists:
                raise RuntimeError("Notification sequence collides with an existing ID")
            transaction.set(
                notification_ref,
                {
                    "maThongBao": notification_id,
                    "maTaiKhoan": account_id,
                    "maDeXuat": proposal_id,
                    "noiDung": content,
                    "daDoc": False,
                    "ngayTao": DichVuXacThuc.gio_utc().isoformat(),
                },
            )
            transaction.set(sequence_ref, {"next_id": notification_id + 1})
            return notification_id

        return save(self.client.transaction())
