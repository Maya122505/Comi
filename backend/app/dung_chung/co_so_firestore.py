"""Lớp cơ sở dùng chung cho các kho dữ liệu Firestore."""

from __future__ import annotations


class KhoDuLieuFirestoreCoSo:
    """Cung cấp client Firestore và các thao tác đọc tài liệu/danh mục dùng chung."""

    def __init__(self, client):
        self.client = client

    def _document(self, collection_name: str, doc_id: str | int) -> dict | None:
        snap = self.client.collection(collection_name).document(str(doc_id)).get()
        if not getattr(snap, "exists", False):
            return None
        return snap.to_dict() or {}

    def _rows(self, collection_name: str) -> list[dict]:
        rows: list[dict] = []
        for snap in self.client.collection(collection_name).stream():
            data = snap.to_dict() or {}
            rows.append(data)
        return rows

    def _catalog(self, name: str) -> list[dict]:
        doc = self._document("catalogs", name) or {}
        items = doc.get("items")
        return list(items) if isinstance(items, list) else []

    @staticmethod
    def _to_int(value, default: int = 0) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return default
