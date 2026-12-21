"""Validate required Firestore indexes and initialize missing ID counters safely."""

import argparse

from google.cloud import firestore

from backend.app.config import Settings
from backend.app.dung_chung.firebase import get_firestore_client

REQUIRED_INDEXES = (
    ("catalog_detail_index", "current"),
    ("catalog_version_index", "current"),
    ("catalog_dish_index", "current"),
    ("catalog_profile_index", "tools"),
    ("catalog_profile_index", "ingredients"),
    ("catalog_price_order", "current"),
)

SEQUENCES = (
    ("account_sequence", "accounts", "maTaiKhoan"),
    ("ingredient_sequence", "ingredients", "maNguyenLieu"),
    ("ingredient_price_history_sequence", "legacy_LichSuGiaNguyenLieu", "maLichSu"),
    ("dish_sequence", "dishes", "maMon"),
    ("version_sequence", "dishes", "maPhienBan"),
    ("tool_sequence", "tools", "maDungCu"),
    ("unit_sequence", "units", "maDonVi"),
    ("proposal_sequence", "legacy_DeXuatMon", "maDeXuat"),
    ("notification_sequence", "legacy_ThongBao", "maThongBao"),
    ("shopping_batch_sequence", "shopping_batches", "maDotMua"),
    ("community_sequence", "legacy_ThucDonCongDong", "maMau"),
    ("reused_sequence", "reused_meals", "maBuaDungLai"),
    ("market_report_sequence", "legacy_BaoGiaThiTruong", "maBaoGia"),
    ("legacy_GhiNhoTroLyAI_sequence", "legacy_GhiNhoTroLyAI", "maGhiNho"),
    ("legacy_LichSuTroLyAI_sequence", "legacy_LichSuTroLyAI", "maTinNhan"),
)


def next_identity(rows, field):
    if field == "maPhienBan":
        return max((version[field] for row in rows for version in row.get("phienBan", [])), default=0) + 1
    if field == "maNguyenLieu":
        return max((int(row[field][2:]) for row in rows), default=0) + 1
    return max((int(row[field]) for row in rows), default=0) + 1


def check_indexes(client):
    return [f"{collection}/{document}" for collection, document in REQUIRED_INDEXES
            if not client.collection(collection).document(document).get(timeout=15, retry=None).exists]


def initialize_sequences(client):
    """Only advance allocator metadata. Never modify or delete business documents."""
    result = {}
    for sequence, collection, field in SEQUENCES:
        ref = client.collection("migration_meta").document(sequence)

        @firestore.transactional
        def initialize(txn):
            saved = ref.get(transaction=txn)
            rows = [snapshot.to_dict() for snapshot in client.collection(collection).stream(transaction=txn)]
            required = next_identity(rows, field)
            existing = saved.to_dict().get("next_id", 0) if saved.exists else 0
            if type(existing) is not int or existing < 0:
                raise ValueError(f"Invalid counter: {sequence}")
            value = max(required, existing)
            if value != existing:
                txn.set(ref, {"next_id": value})
            return value

        result[sequence] = initialize(client.transaction())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--initialize-sequences", action="store_true", help="Advance missing or stale allocator metadata")
    args = parser.parse_args()
    settings = Settings.from_env()
    if settings.storage_backend != "firestore":
        raise SystemExit("Set COMI_STORAGE_BACKEND=firestore and Firebase credentials first.")
    client = get_firestore_client(settings.firebase_project_id, settings.firebase_client_email, settings.firebase_private_key)
    missing = check_indexes(client)
    if missing:
        raise SystemExit("Missing required indexes: " + ", ".join(missing))
    if args.initialize_sequences:
        counters = initialize_sequences(client)
        print(f"Initialized or verified {len(counters)} ID counters.")
    else:
        missing_counters = [name for name, _, _ in SEQUENCES if not client.collection("migration_meta").document(name).get(timeout=15, retry=None).exists]
        if missing_counters:
            print("Missing ID counters: " + ", ".join(missing_counters))
    print(f"Required indexes reachable in {client.project}.")


if __name__ == "__main__":
    main()
