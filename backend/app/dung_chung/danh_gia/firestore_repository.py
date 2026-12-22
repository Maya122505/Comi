"""Firestore storage for app feedback with the existing API contract."""

import datetime as dt

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.firebase import legacy_document_id


class FirestoreFeedbackRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)
        self.collection = client.collection("legacy_DanhGiaUngDung")

    def _document(self, account_id):
        return self.collection.document(legacy_document_id(account_id))

    def read(self, account_id):
        snapshot = self._document(account_id).get()
        if not snapshot.exists:
            return {"review": None}
        row = snapshot.to_dict()
        return {"review": {"soSao": row["soSao"], "noiDung": row["noiDung"]}}

    def save(self, account_id, stars, content):
        review = {"soSao": stars, "noiDung": (content or "").strip() or None}
        self._document(account_id).set({
            "maTaiKhoan": account_id,
            **review,
            "ngayCapNhat": dt.datetime.now(dt.UTC).replace(tzinfo=None).isoformat(),
        })
        return {"review": review}

    def list_admin(self, offset):
        rows = [snapshot.to_dict() for snapshot in self.collection.stream()]
        rows.sort(key=lambda row: (str(row["ngayCapNhat"]), row["maTaiKhoan"]), reverse=True)
        selected = rows[offset : offset + 26]
        items = [
            {
                "soSao": row["soSao"],
                "noiDung": row["noiDung"],
                "ngayCapNhat": dt.datetime.fromisoformat(str(row["ngayCapNhat"]))
                .replace(tzinfo=dt.UTC)
                .isoformat(),
            }
            for row in selected[:25]
        ]
        return {"items": items, "nextOffset": offset + 25 if len(selected) > 25 else None}
