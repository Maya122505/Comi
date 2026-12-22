"""Firestore persistence for AI chat history and memories."""

import datetime as dt
import json
import re
from decimal import Decimal, localcontext
from functools import lru_cache
from pathlib import Path

from google.cloud import firestore
from google.cloud.firestore_v1 import FieldFilter

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.firebase import legacy_document_id
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError, DichVuXacThuc
from backend.app.sinh_vien.tro_ly_ai.dich_vu import (
    DichVuTroLyAI,
    _chuan_hoa_chuoi,
    _diem_khop_gan_dung,
    _khop_cum_tu,
)


@lru_cache(maxsize=1)
def _help_topics():
    path = Path(__file__).resolve().parents[2] / "data" / "assistant_help.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _help_answer(message):
    query = _chuan_hoa_chuoi(message)
    help_cues = (
        "lam sao",
        "o dau",
        "huong dan",
        "the nao",
        "nhu the nao",
        "cach",
        "khong tao duoc",
    )
    specific_actions = (
        "doi mat khau",
        "quen mat khau",
        "ma moi",
        "quet hoa don",
        "tao phong tro",
        "gui de xuat",
        "cam nang",
        "bao loi",
    )
    if not any(_khop_cum_tu(query, cue) for cue in (*help_cues, *specific_actions)):
        return None
    matches = [
        (len(term), topic)
        for topic in _help_topics()
        for term in topic["terms"]
        if _khop_cum_tu(query, _chuan_hoa_chuoi(term))
    ]
    if not matches:
        return None
    topic = max(matches, key=lambda match: match[0])[1]
    return {
        "reply": topic["answer"],
        "mode": "local-rag",
        "suggestions": [],
        "links": [{"label": topic["title"], "href": topic["link"]}],
        "dishes": [],
    }


def _reply(text, suggestions=(), links=()):
    return {
        "reply": text,
        "mode": "local-rag",
        "suggestions": list(suggestions),
        "links": list(links),
        "dishes": [],
    }


def _normalize_question(message):
    query = _chuan_hoa_chuoi(message)
    aliases = {
        "an mon gi": "an gi",
        "an cai gi": "an gi",
        "lam gi an": "nau gi",
        "chua biet an gi": "an gi",
        "nen an mon nao": "an gi",
        "mon de lam": "mon de nau",
        "mon don gian": "mon de nau",
        "de che bien": "de nau",
        "an dam bac": "mon re",
        "it ton tien": "mon re",
        "tui tien eo hep": "mon re",
        "gia binh dan": "mon re",
        "khau vi chay": "mon chay",
        "an thuan chay": "mon chay",
        "con lai nhung gi": "con gi",
        "tu mat": "tu lanh",
        "ngan mat": "tu lanh",
        "tien an con lai": "ngan sach con lai",
        "tien an con bao nhieu": "ngan sach con bao nhieu",
        "da tieu bao nhieu": "chi tieu bao nhieu",
        "da chi bao nhieu": "chi tieu bao nhieu",
        "lich an": "thuc don",
        "ke hoach bua an": "thuc don",
        "nau nhu the nao": "cach nau",
        "che bien the nao": "cach nau",
        "lam nhu nao": "cach lam",
        "lam the nao de nau": "cach nau",
        "huong dan che bien": "cach nau",
        "bao nhieu tien mot suat": "gia mon",
        "mat may phut": "thoi gian nau",
        "co cach nao khac": "mon khac",
        "doi mon khac": "mon khac",
    }
    for phrase, replacement in sorted(aliases.items(), key=lambda item: -len(item[0])):
        query = re.sub(rf"\b{re.escape(phrase)}\b", replacement, query)
    return query


def _conversation_reply(query):
    if query in {"chao", "xin chao", "hello", "hi", "alo", "hey", "chao ban", "chao comi"}:
        return _reply(
            "Chào bạn! Hôm nay bạn muốn tìm món ăn, tính chi phí hay xem nguyên liệu đang có?",
            ["Có gì trong tủ lạnh?", "Gợi ý món dễ nấu", "Ngân sách tuần còn bao nhiêu?"],
        )
    if query in {
        "cam on",
        "cam on ban",
        "thanks",
        "thank you",
        "ok",
        "okay",
        "duoc roi",
        "hieu roi",
        "hay qua",
    }:
        return _reply(
            "Rất vui vì đã hỗ trợ bạn. Khi cần tìm món hoặc kiểm tra chi tiêu, cứ đặt câu hỏi nhé."
        )
    if query in {
        "ban la ai",
        "may la ai",
        "chatbot la gi",
        "comi la gi",
        "ban lam duoc gi",
        "ban biet gi",
        "co the hoi gi",
        "giup duoc gi",
    }:
        return _reply(
            "Mình là trợ lý Comi. Mình có thể tra cứu công thức, gợi ý món theo nguyên liệu và mức giá, xem thực đơn, ngân sách, tủ lạnh và hướng dẫn dùng ứng dụng.",
            ["Món nào dưới 25k?", "Cách lập thực đơn?", "Tủ lạnh còn gì?"],
        )
    return None


def _unknown_reply(query):
    if any(
        _khop_cum_tu(query, value)
        for value in (
            "cach nau",
            "cach lam",
            "cong thuc",
            "huong dan nau",
            "nau mon",
            "gia mon",
            "thoi gian nau",
        )
    ):
        return _reply(
            "Mình chưa xác định được đúng món trong Kho món Comi. Bạn có thể nhập tên món đầy đủ để mình kiểm tra, hoặc mở Kho món để tìm công thức có sẵn.",
            links=[{"label": "Mở Kho món", "href": "#/dishes"}],
        )
    return _reply(
        "Mình chưa có đủ thông tin để trả lời chắc chắn câu này. Nếu câu hỏi liên quan đến Comi, hãy cho mình biết bạn đang cần hỗ trợ về món ăn, chi tiêu, tủ lạnh hay một chức năng cụ thể nhé."
    )


class FirestoreAiRepository(KhoDuLieuFirestoreCoSo):
    def __init__(self, client):
        super().__init__(client)

    def _rows(self, collection, account_id):
        return [
            snapshot.to_dict()
            for snapshot in self.client.collection(collection)
            .where(filter=FieldFilter("maTaiKhoan", "==", account_id))
            .stream()
        ]

    def _append(self, collection_name, id_field, values):
        collection = self.client.collection(collection_name)
        sequence = self.client.collection("migration_meta").document(collection_name + "_sequence")
        initial = 1
        if not sequence.get().exists:
            initial = (
                max((row.to_dict().get(id_field, 0) for row in collection.stream()), default=0) + 1
            )

        @firestore.transactional
        def commit(txn):
            snapshot = sequence.get(transaction=txn)
            first = snapshot.to_dict()["next_id"] if snapshot.exists else initial
            refs = [
                collection.document(legacy_document_id(first + offset))
                for offset in range(len(values))
            ]
            if any(ref.get(transaction=txn).exists for ref in refs):
                raise AuthError(
                    409, "AI_SEQUENCE_CONFLICT", "Vui lòng thử lại thao tác lưu hội thoại."
                )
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
                {
                    "id": row["maTinNhan"],
                    "role": row["vaiTro"],
                    "content": row["noiDung"],
                    "mode": row.get("cheDo"),
                    "createdAt": row.get("ngayTao"),
                }
                for row in messages
            ],
            "memories": [
                {"maGhiNho": row["maGhiNho"], "noiDung": row["noiDung"]}
                for row in reversed(memories)
            ],
            "memoryAvailable": True,
        }

    def clear_history(self, account_id):
        rows = self._rows("legacy_LichSuTroLyAI", account_id)
        batch = self.client.batch()
        for row in rows:
            batch.delete(
                self.client.collection("legacy_LichSuTroLyAI").document(
                    legacy_document_id(row["maTinNhan"])
                )
            )
        batch.commit()
        return {"cleared": True, "memoryAvailable": True}

    def add_memory(self, account_id, content):
        value = " ".join((content or "").strip().split())
        if not value:
            raise AuthError(422, "EMPTY_MEMORY", "Nội dung ghi nhớ không được để trống.")
        value = value[:300]
        memory_id = self._append(
            "legacy_GhiNhoTroLyAI",
            "maGhiNho",
            [
                {
                    "maTaiKhoan": account_id,
                    "noiDung": value,
                    "ngayTao": DichVuXacThuc.gio_utc().isoformat(),
                }
            ],
        )
        return {"memory": {"maGhiNho": memory_id, "noiDung": value}, "memoryAvailable": True}

    def delete_memory(self, account_id, memory_id):
        ref = self.client.collection("legacy_GhiNhoTroLyAI").document(legacy_document_id(memory_id))
        snapshot = ref.get()
        row = snapshot.to_dict() if snapshot.exists else None
        if row is None or row.get("maTaiKhoan") != account_id:
            return {"deleted": False, "memories": [], "memoryAvailable": True}
        ref.delete()
        return {
            "deleted": True,
            "memories": self.history(account_id)["memories"],
            "memoryAvailable": True,
        }

    def save_turn(self, account_id, user_content, assistant_content, mode="local"):
        now = DichVuXacThuc.gio_utc().isoformat()
        self._append(
            "legacy_LichSuTroLyAI",
            "maTinNhan",
            [
                {
                    "maTaiKhoan": account_id,
                    "vaiTro": "user",
                    "noiDung": user_content[:2000],
                    "cheDo": None,
                    "ngayTao": now,
                },
                {
                    "maTaiKhoan": account_id,
                    "vaiTro": "assistant",
                    "noiDung": assistant_content[:2000],
                    "cheDo": mode[:16],
                    "ngayTao": now,
                },
            ],
        )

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

    def _catalog_candidates(self, account_id, profile, pantry):
        from backend.app.dung_chung.com_kem.com_kem import ComKem
        from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
        from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
        from backend.app.sinh_vien.gia_ca_nhan.dich_vu import DichVuGiaCaNhan
        from backend.app.sinh_vien.kho_nguyen_lieu.firestore_repository import (
            FirestorePantryRepository,
            current_recipe_catalog,
        )

        dishes, versions = current_recipe_catalog(self.client)
        snapshot = self.client.collection("catalog_detail_index").document("current").get()
        if not snapshot.exists:
            raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải kho món.")
        catalog = snapshot.to_dict()
        ingredients = {row["maNguyenLieu"]: row for row in catalog["ingredients"]}
        units = {row["maDonVi"]: row["kyHieu"] for row in catalog["units"]}
        pantry_store = FirestorePantryRepository(self.client)
        favorites = set(pantry_store.preferences(account_id, "legacy_MonYeuThich"))
        blocked = set(pantry_store.preferences(account_id, "legacy_MonKhongThich"))
        avoid = {row["maNguyenLieu"] for key in ("diUng", "khongMuonAn") for row in profile[key]}
        pantry_ids = {row["maNguyenLieu"] for row in pantry if row.get("trangThaiHan") != "HET_HAN"}
        personal = {
            row["maNguyenLieu"]: row["giaCaNhan"]
            for row in self._rows("legacy_GiaNguyenLieuCaNhan", account_id)
        }
        factor = Decimal(profile["heSoGiaKhuVuc"])
        allowed_tools = {row["maDungCu"] for row in profile["dungCu"]}
        rice_ids = {row["maMon"] for row in ComKem.danh_sach_ma()}
        candidates = []
        for dish in dishes:
            dish_id = dish["maMon"]
            if dish_id in blocked or dish_id in rice_ids:
                continue
            if dish["trangThai"] != "CONG_KHAI" and not (
                dish["trangThai"] == "RIENG_TU" and dish.get("ownerAccountId") == account_id
            ):
                continue
            if profile["cheDoAn"] == "CHAY_TRUONG" and dish.get("loaiChayMan") != "CHAY":
                continue
            version = versions.get(str(dish["maPhienBan"])) or {}
            if version.get("trangThaiPhienBan", "HIEU_LUC") != "HIEU_LUC":
                continue
            leaves = version.get("nguyenLieu", version.get("ingredients", []))
            codes = {row["maNguyenLieu"] for row in leaves}
            if not codes or codes & avoid or not codes <= ingredients.keys():
                continue
            tools = version.get("dungCu", [])
            if allowed_tools and not {row["maDungCu"] for row in tools} <= allowed_tools:
                continue
            total = None
            try:
                with localcontext() as decimal_context:
                    decimal_context.prec = 38
                    total = Decimal(0)
                    for leaf in leaves:
                        ingredient = ingredients[leaf["maNguyenLieu"]]
                        if (
                            ingredient.get("trangThai") not in ("DANG_SU_DUNG", "RIENG_TU")
                            or ingredient.get("giaThamChieu") is None
                        ):
                            raise ValueError("Unpriced ingredient")
                        conversions = {
                            row["maDonVi"]: Decimal(str(row["heSoQuyDoi"]))
                            for row in ingredient.get("donViQuyDoi", [])
                        }
                        source = conversions[leaf["maDonVi"]]
                        price_factor = conversions[ingredient["maDonViTinhGia"]]
                        if (
                            source <= 0
                            or price_factor <= 0
                            or conversions.get(ingredient["maDonViChuan"]) != 1
                        ):
                            raise ValueError("Invalid conversion")
                        price = DichVuGiaCaNhan.tinh_gia_hieu_luc(
                            ingredient["giaThamChieu"], personal.get(leaf["maNguyenLieu"]), factor
                        )
                        total += QuyTacCongThuc.tinh_tien_dong_da_chot(
                            Decimal(str(leaf["soLuong"])) * source, price, price_factor
                        )
            except (KeyError, ValueError, TypeError, ArithmeticError):
                total = None
            content = NoiDungCongThuc.cac_truong(version)
            prep, cook = content.get("thoiGianChuanBi"), content.get("thoiGianNau")
            minutes = (prep or 0) + (cook or 0) if prep is not None or cook is not None else None
            candidates.append(
                {
                    "maMon": dish_id,
                    "maPhienBan": dish["maPhienBan"],
                    "tenMon": dish["tenMon"],
                    "tenChuan": _chuan_hoa_chuoi(dish["tenMon"]),
                    "loaiChayMan": dish["loaiChayMan"],
                    "loaiMon": dish.get("loaiMon"),
                    "calo": dish.get("calo"),
                    "thoiGianNauPhut": minutes,
                    "giaUocTinh": str(total) if total is not None else None,
                    "dungCu": [row["tenDungCuChot"] for row in tools if row.get("tenDungCuChot")],
                    "nguyenLieuIds": codes,
                    "soNguyenLieuCoSan": len(codes & pantry_ids),
                    "tongNguyenLieu": len(codes),
                    "yeuThich": dish_id in favorites,
                    "soLanDaNau": 0,
                    "congThuc": {
                        "maMon": dish_id,
                        "tenMon": dish["tenMon"],
                        "loaiChayMan": dish["loaiChayMan"],
                        "thoiGianNauPhut": minutes,
                        "calo": dish.get("calo"),
                        "nguyenLieu": [
                            f"{ingredients[row['maNguyenLieu']]['tenNguyenLieu']}: {row['soLuong']} {units.get(row['maDonVi'], '')}"
                            for row in leaves
                        ],
                        "dungCu": [
                            row["tenDungCuChot"] for row in tools if row.get("tenDungCuChot")
                        ],
                        "cacBuoc": [],
                        "huongDanNau": content.get("huongDanCheBien") or "",
                    },
                }
            )
        candidates.sort(
            key=lambda row: (
                -row["soNguyenLieuCoSan"],
                -int(row["yeuThich"]),
                row["thoiGianNauPhut"] or 999,
                row["maMon"],
            )
        )
        return candidates, [
            row for row in ingredients.values() if row.get("trangThai") == "DANG_SU_DUNG"
        ]

    @staticmethod
    def _match_ingredients(query, candidates, catalog):
        """Prefer explicit named ingredients; never fuzzy-match price/time prose as food."""
        normalized = _chuan_hoa_chuoi(query)
        excluded = {"nuoc", "muoi", "duong", "dau", "com", "mon", "an", "nau"}
        named = [(_chuan_hoa_chuoi(row["tenNguyenLieu"]), row) for row in catalog]
        named = [(name, row) for name, row in named if name not in excluded and len(name) >= 2]
        matched = sorted(
            [(name, row) for name, row in named if _khop_cum_tu(normalized, name)],
            key=lambda pair: -len(pair[0]),
        )
        selected = []
        labels = []
        identities = set()
        for name, row in matched:
            if any(_khop_cum_tu(existing, name) for existing in selected):
                continue
            selected.append(name)
            identities.add(row["maNguyenLieu"])
            labels.append(row["tenNguyenLieu"])
        aliases = {
            "trung": ("trứng", ("trung ga", "trung vit", "trung cut")),
            "thit bam": ("thịt bằm", ("thit heo xay", "thit bo xay", "thit heo bam")),
            "thit xay": ("thịt xay", ("thit heo xay", "thit bo xay", "thit heo bam")),
            "dau phu": ("đậu phụ", ("dau hu", "dau phu")),
        }
        for alias, (label, variants) in aliases.items():
            if not _khop_cum_tu(normalized, alias) or any(
                _khop_cum_tu(name, alias) for name in selected
            ):
                continue
            ids = {
                row["maNguyenLieu"]
                for name, row in named
                if any(_khop_cum_tu(name, variant) for variant in variants)
            }
            if ids - identities:
                identities.update(ids)
                labels.append(label)
        if not identities and len(normalized.split()) <= 3:
            close = [
                (name, row)
                for name, row in named
                if _diem_khop_gan_dung(normalized, name, nguong=0.92) >= 0.92
            ]
            if len(close) == 1:
                identities.add(close[0][1]["maNguyenLieu"])
                labels.append(close[0][1]["tenNguyenLieu"])
        if not identities:
            return None
        return DichVuTroLyAI._xep_mon_theo_nguyen_lieu(
            candidates, identities, labels, limit=len(candidates) or 6
        )

    def prepare_answer(self, account_id, message, history, memories, name=""):
        """Use the existing Vietnamese RAG rules with Firestore data and conversation context."""
        from backend.app.sinh_vien.ho_so.firestore_repository import FirestoreProfileRepository
        from backend.app.sinh_vien.kho_nguyen_lieu.firestore_repository import (
            FirestorePantryRepository,
        )
        from backend.app.sinh_vien.thong_ke.firestore_repository import (
            FirestoreStatisticsRepository,
        )
        from backend.app.sinh_vien.thuc_don.dich_vu import DichVuThucDon
        from backend.app.sinh_vien.thuc_don.firestore_repository import FirestoreMenuRepository

        help_answer = _help_answer(message)
        if help_answer:
            return help_answer, {}, False

        service = DichVuTroLyAI(None)

        def mentions(text, phrases):
            return any(_khop_cum_tu(text, phrase) for phrase in phrases)

        original = _normalize_question(message)
        conversation = _conversation_reply(original)
        if conversation:
            return conversation, {}, False
        if mentions(
            original,
            (
                "tai sao",
                "vi sao",
                "giai thich",
                "so sanh",
                "co tot khong",
                "co hai khong",
                "co an duoc khong",
                "co nguy hiem khong",
            ),
        ):
            return (
                _reply(
                    "Mình chưa có căn cứ để giải thích hoặc đánh giá chắc chắn câu hỏi này từ dữ liệu Comi. Bạn có thể hỏi về thông tin công thức hoặc một chức năng cụ thể trong ứng dụng."
                ),
                {},
                False,
            )
        previous_user = next(
            (turn["content"] for turn in reversed(history) if turn.get("role") == "user"), ""
        )
        previous_reply = next(
            (turn["content"] for turn in reversed(history) if turn.get("role") == "assistant"), ""
        )
        alternate = bool(
            previous_user
            and mentions(
                original, ("mon khac", "con mon nao", "con gi khac", "re hon", "nhanh hon")
            )
        )
        followup = alternate or bool(
            previous_user
            and mentions(original, ("mon do", "mon nay", "cai do", "cai nay", "vay thi", "the con"))
        )
        query = f"{previous_user} {message}" if followup else message
        if mentions(original, ("re hon",)):
            query += " rẻ nhất"
        if mentions(original, ("nhanh hon",)):
            query += " nấu nhanh"
        normalized = _normalize_question(query)
        health = mentions(
            normalized,
            (
                "suc khoe",
                "can nang",
                "uong nuoc",
                "bao nhieu ly",
                "huy hieu",
                "chuoi ngay",
                "chuoi nau an",
                "thanh tich",
            ),
        )
        finance = mentions(
            normalized,
            (
                "ngan sach",
                "chi tieu",
                "tien an",
                "tiet kiem tien an",
                "thong ke",
                "di cho",
                "mua sam",
                "danh sach mua",
                "can mua",
            ),
        )
        menu = mentions(
            normalized,
            ("thuc don", "tuan nay", "hom nay an", "bua sang", "bua trua", "bua toi", "bua chieu"),
        )
        profile_question = mentions(
            normalized, ("ho so", "di ung", "che do an", "so nguoi", "dung cu cua minh")
        )
        memory_question = mentions(
            normalized, ("ghi nho gi", "dang nho gi", "ban nho gi", "nho gi ve minh", "nho gi")
        )
        dish_intent = mentions(
            normalized,
            (
                "goi y mon",
                "nau gi",
                "an gi",
                "mon nao",
                "mon gi",
                "lam mon gi",
                "mon chay",
                "mon man",
                "cach nau",
                "cong thuc",
                "cach lam",
                "nguyen lieu",
                "tu lanh",
                "mon ngon",
                "hay nau",
                "yeu thich",
                "nau duoc",
                "mon re",
                "mon de nau",
                "mon nhanh",
                "mon gia",
                "mon duoi",
                "mon trong",
                "mon tiet kiem",
                "gia mon",
                "thoi gian nau",
            ),
        )
        recommendation = mentions(
            original,
            (
                "goi y mon",
                "nau gi",
                "an gi",
                "mon nao",
                "mon gi",
                "lam mon gi",
                "mon chay",
                "mon man",
                "mon ngon",
                "nau duoc",
                "mon re",
                "mon nhanh",
                "mon phu hop",
                "mon de nau",
                "mon gia",
                "mon duoi",
                "mon trong",
                "mon tiet kiem",
                "mon nao ngon",
                "an uong the nao",
            ),
        )
        planned_menu_question = menu and mentions(
            original,
            (
                "thuc don hom nay",
                "hom nay thuc don",
                "thuc don tuan",
                "da len lich",
                "da lap thuc don",
                "trong thuc don",
                "lich an hom nay",
                "lich an tuan",
            ),
        )
        if planned_menu_question:
            recommendation = False
        if len(original.split()) > 3 and not any(
            (
                dish_intent,
                recommendation,
                alternate,
                followup,
                finance,
                menu,
                health,
                profile_question,
                memory_question,
            )
        ):
            return _unknown_reply(original), {}, False
        if recommendation and mentions(
            original,
            (
                "khong an",
                "khong dung",
                "khong co",
                "khong can",
                "khong muon",
                "tru mon",
                "ngoai mon",
            ),
        ):
            return (
                _reply(
                    "Mình cần biết chính xác nguyên liệu hoặc dụng cụ bạn muốn loại trừ để tránh gợi ý sai. Bạn có thể cập nhật nguyên liệu cần tránh và dụng cụ đang có trong Hồ sơ, sau đó hỏi lại món phù hợp nhé.",
                    links=[{"label": "Cấu hình Hồ sơ", "href": "#/profile"}],
                ),
                {},
                False,
            )
        profile = FirestoreProfileRepository(self.client).read(account_id)
        pantry = FirestorePantryRepository(self.client).list(account_id)
        today = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date()
        start = DichVuThucDon.dau_tuan(today)
        context = {
            "hoTen": name,
            "homNay": today.isoformat(),
            "dauTuan": start.isoformat(),
            "hoSo": profile,
            "tuLanh": pantry,
            "ghiNho": memories,
        }
        if health and not dish_intent:
            reply, suggestions = self.local_answer(account_id, query)
            return (
                {
                    "reply": reply,
                    "mode": "local-rag",
                    "suggestions": suggestions,
                    "links": [{"label": "Mở Hồ sơ", "href": "#/profile"}],
                    "dishes": [],
                },
                context,
                followup,
            )
        if finance and mentions(normalized, ("thang nay", "thang")) and not recommendation:
            reply, suggestions = self.local_answer(account_id, "thống kê chi tiêu tháng")
            return (
                {
                    "reply": reply,
                    "mode": "local-rag",
                    "suggestions": suggestions,
                    "links": [{"label": "Mở Thống kê", "href": "#/statistics"}],
                    "dishes": [],
                },
                context,
                followup,
            )
        if finance:
            stats = FirestoreStatisticsRepository(self.client).week(account_id, start)
            context["thongKeTuan"] = stats | {
                "nganSachConLai": stats.get("chenhLech"),
                "tongDuToan": (stats.get("plan") or {}).get("tongChiPhiDuKien"),
            }
        shopping = mentions(
            normalized, ("di cho", "mua sam", "danh sach mua", "can mua", "dot mua")
        )
        if menu or shopping:
            context["thucDonTuan"] = FirestoreMenuRepository(self.client).week(account_id, start)
        if finance or menu or profile_question or memory_question or health:
            ordinary = not dish_intent and not alternate
        else:
            ordinary = False
        candidates = []
        catalog = []
        previous_dishes = []
        if not ordinary:
            try:
                candidates, catalog = self._catalog_candidates(account_id, profile, pantry)
            except AuthError as error:
                if error.code != "CATALOG_UNAVAILABLE":
                    raise
                return (
                    _reply(
                        "Kho món đang tạm thời không truy cập được. Bạn hãy thử tra cứu lại sau ít phút nhé."
                    ),
                    context,
                    False,
                )
            if alternate and previous_reply:
                previous_normalized = _chuan_hoa_chuoi(previous_reply)
                previous_dishes = [
                    row for row in candidates if _khop_cum_tu(previous_normalized, row["tenChuan"])
                ]
                candidates = [
                    row
                    for row in candidates
                    if not _khop_cum_tu(previous_normalized, row["tenChuan"])
                ]
        context["tatCaMonHopLe"] = candidates
        context["monGoiY"] = candidates[:15]
        context["monHayNau"] = [row for row in candidates if row["yeuThich"]][:5]
        filters = service._phan_tich_bo_loc(normalized, candidates)
        if mentions(original, ("re hon",)):
            prices = [
                Decimal(row["giaUocTinh"])
                for row in previous_dishes
                if row.get("giaUocTinh") is not None
            ]
            if prices:
                limit = min(prices) - 1
                filters["giaToiDa"] = (
                    min(limit, filters["giaToiDa"]) if filters["giaToiDa"] is not None else limit
                )
                filters["coLoc"] = True
        if mentions(original, ("nhanh hon",)):
            minutes = [
                row["thoiGianNauPhut"]
                for row in previous_dishes
                if row.get("thoiGianNauPhut") is not None
            ]
            if minutes:
                limit = min(minutes) - 1
                filters["thoiGianToiDa"] = (
                    min(limit, filters["thoiGianToiDa"])
                    if filters["thoiGianToiDa"] is not None
                    else limit
                )
                filters["coLoc"] = True
        recipe_request = mentions(
            normalized,
            (
                "cach nau",
                "cong thuc",
                "cach lam",
                "huong dan nau",
                "nau mon",
                "gia mon",
                "thoi gian nau",
            ),
        )
        if (
            followup
            and not alternate
            and previous_reply
            and mentions(original, ("mon do", "mon nay"))
        ):
            referred = [
                row
                for row in candidates
                if _khop_cum_tu(_chuan_hoa_chuoi(previous_reply), row["tenChuan"])
            ]
            if len(referred) == 1:
                context["congThucKhop"] = referred[0]["congThuc"]
            elif len(referred) > 1:
                return (
                    {
                        "reply": "Bạn muốn hỏi món nào trong các món vừa gợi ý? Hãy chọn tên món để mình tra cứu đúng công thức.",
                        "mode": "local-rag",
                        "suggestions": [row["tenMon"] for row in referred[:4]],
                        "links": [],
                        "dishes": [],
                    },
                    context,
                    True,
                )
        if (
            not context.get("congThucKhop")
            and (recipe_request or len(normalized.split()) <= 6)
            and not alternate
        ):
            exact = [row for row in candidates if _khop_cum_tu(normalized, row["tenChuan"])]
            matched = max(exact, key=lambda row: len(row["tenChuan"]), default=None)
            if not matched and not recipe_request and len(normalized.split()) <= 3:
                matched = service._tim_mon_theo_cau_hoi(normalized, candidates)
            if matched and (recipe_request or _khop_cum_tu(normalized, matched["tenChuan"])):
                context["congThucKhop"] = matched["congThuc"]
        if (
            recommendation or not (finance or menu or profile_question or memory_question)
        ) and not context.get("congThucKhop"):
            context["ragNguyenLieu"] = self._match_ingredients(query, candidates, catalog)
        if memory_question:
            response = service._tra_loi_ghi_nho(context)
            known = True
        elif planned_menu_question:
            response = service._tra_loi_thuc_don(context)
            known = True
        elif context.get("congThucKhop") and recipe_request:
            response = service._tra_loi_cong_thuc(context["congThucKhop"])
            known = True
        elif recipe_request and not recommendation:
            response = _unknown_reply(original)
            known = False
        elif filters["coLoc"] and (dish_intent or alternate):
            rag = context.get("ragNguyenLieu") or {}
            filtered = rag.get("monKhop") if rag.get("nguyenLieuTimThay") else candidates
            response = service._tra_loi_goi_y_mon(
                context | {"tatCaMonHopLe": filtered or [], "monGoiY": filtered or []},
                bo_loc=filters,
            )
            known = True
        elif alternate:
            response = service._tra_loi_goi_y_mon(context, bo_loc=filters)
            known = True
        elif mentions(original, ("tu lanh", "kho nguyen lieu")) and not context.get(
            "ragNguyenLieu"
        ):
            if recommendation:
                response = self.recipe_or_pantry_answer(
                    account_id, normalized
                ) or service._tra_loi_tu_lanh(context)
            else:
                names = [item.get("tenNguyenLieu") for item in pantry if item.get("tenNguyenLieu")]
                text = (
                    f"Tủ lạnh của bạn có {len(names)} nguyên liệu: {', '.join(names[:20])}."
                    if names
                    else "Tủ lạnh của bạn hiện chưa ghi nhận nguyên liệu nào."
                )
                response = _reply(
                    text,
                    ["Tủ lạnh nấu được món gì?"],
                    [{"label": "Mở Tủ lạnh", "href": "#/pantry"}],
                )
            known = True
        elif recommendation:
            rag = context.get("ragNguyenLieu") or {}
            has_named_ingredient = mentions(
                original, ("nau voi", "nau cung", "lam voi", "co nguyen lieu", "voi nguyen lieu")
            )
            if rag.get("nguyenLieuTimThay"):
                response = service._tra_loi_theo_nguyen_lieu(rag)
            elif has_named_ingredient:
                response = _reply(
                    "Mình chưa nhận diện được nguyên liệu bạn muốn dùng. Hãy nhập tên nguyên liệu cụ thể để mình tìm món phù hợp trong Kho món."
                )
            else:
                response = service._tra_loi_goi_y_mon(context, bo_loc=filters)
            known = True
        elif context.get("congThucKhop"):
            response = service._tra_loi_cong_thuc(context["congThucKhop"])
            known = True
        elif context.get("ragNguyenLieu") and (dish_intent or len(original.split()) <= 3):
            response = service._tra_loi_theo_nguyen_lieu(context["ragNguyenLieu"])
            known = True
        elif shopping:
            response = service._tra_loi_di_cho(context)
            known = True
        elif finance:
            response = service._tra_loi_ngan_sach(
                context, hoi_meo=mentions(original, ("meo", "tiet kiem"))
            )
            known = True
        elif menu:
            response = service._tra_loi_thuc_don(context)
            known = True
        elif profile_question:
            response = service._tra_loi_ho_so(context)
            known = True
        elif dish_intent:
            response = _unknown_reply(original)
            known = False
        else:
            known = False
            response = _unknown_reply(original)
        response["mode"] = "local-rag"
        wants_gemini = (
            not known
            or followup
            or len(original.split()) > 12
            or mentions(
                original,
                ("tai sao", "vi sao", "so sanh", "giai thich", "thay the", "ke hoach", "nen lam"),
            )
        )
        return response, context, wants_gemini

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
            reply = (
                f"Ngân sách tuần hiện tại của bạn là {budget}đ."
                if budget
                else "Bạn chưa thiết lập ngân sách tuần trong Hồ sơ."
            )
            return reply, ["Mở Cấu hình", "Xem thống kê"]
        if any(
            key in text
            for key in (
                "sức khỏe",
                "suc khoe",
                "cân nặng",
                "can nang",
                "uống nước",
                "uong nuoc",
                "bao nhiêu ly",
                "bao nhieu ly",
            )
        ):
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
        if (
            "huy hiệu" in text
            or "huy hieu" in text
            or "chuỗi" in text
            or "chuoi" in text
            or "thành tích" in text
        ):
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
                reply = (
                    "Mình đang ghi nhớ: "
                    + "; ".join(item["noiDung"] for item in memories[:8])
                    + "."
                )
            else:
                reply = "Hiện mình chưa có ghi nhớ nào về bạn."
            return reply, ["Ghi nhớ điều mới", "Gợi ý món"]
        if "thực đơn" in text or "thuc don" in text or "tuần này" in text or "tuan nay" in text:
            from backend.app.sinh_vien.thuc_don.dich_vu import DichVuThucDon
            from backend.app.sinh_vien.thuc_don.firestore_repository import FirestoreMenuRepository

            week = FirestoreMenuRepository(self.client).week(account_id, DichVuThucDon.dau_tuan())
            meals = [meal for day in week.get("days", []) for meal in day.get("meals", [])]
            dishes = [
                dish.get("tenMon")
                for meal in meals
                for dish in meal.get("dishes", [])
                if dish.get("tenMon")
            ]
            reply = (
                "Tuần này chưa có thực đơn được xác nhận."
                if not dishes
                else "Thực đơn tuần này có: " + ", ".join(dishes[:8]) + "."
            )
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
            names = [
                item.get("tenMon") for item in result.get("readyNow", []) if item.get("tenMon")
            ]
            reply = (
                ("Bạn có thể nấu ngay: " + ", ".join(names[:5]) + ".")
                if names
                else "Chưa có món nào đủ nguyên liệu trong tủ lạnh; hãy thêm nguyên liệu hoặc xem món thiếu ít nguyên liệu."
            )
            return reply, ["Mở Tủ lạnh", "Lập thực đơn"]
        return (
            "Mình đang dùng dữ liệu Firebase hiện có. Bạn có thể hỏi về tủ lạnh hoặc yêu cầu gợi ý món để mình tra cứu.",
            ["Gợi ý món từ tủ lạnh", "Mở Tủ lạnh"],
        )

    def recipe_or_pantry_answer(self, account_id, message):
        """Return grounded recipe details and current pantry suggestions, including UI cards."""
        from backend.app.dung_chung.com_kem.com_kem import ComKem
        from backend.app.sinh_vien.kho_mon_an.firestore_detail_repository import (
            FirestoreDishDetailRepository,
        )
        from backend.app.sinh_vien.kho_nguyen_lieu.firestore_repository import (
            FirestorePantryRepository,
        )
        from backend.app.sinh_vien.tro_ly_ai.dich_vu import (
            DichVuTroLyAI,
            _chuan_hoa_chuoi,
            _diem_khop_gan_dung,
        )

        normalized = _chuan_hoa_chuoi(message)
        if any(
            key in normalized
            for key in ("cach nau", "cong thuc", "cach lam", "huong dan", "nau mon")
        ):
            snapshot = self.client.collection("catalog_dish_index").document("current").get()
            if not snapshot.exists:
                raise AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải kho món.")
            candidates = []
            for row in snapshot.to_dict()["items"]:
                if ComKem.la_mon_com(row["maMon"]) or (
                    row["trangThai"] != "CONG_KHAI"
                    and not (
                        row["trangThai"] == "RIENG_TU" and row.get("ownerAccountId") == account_id
                    )
                ):
                    continue
                name = _chuan_hoa_chuoi(row["tenMon"])
                score = _diem_khop_gan_dung(normalized, name, nguong=0.78)
                if score > 0:
                    candidates.append((score, len(name), row["maMon"]))
            if candidates:
                dish_id = max(candidates)[2]
                detail = FirestoreDishDetailRepository(self.client).detail(account_id, dish_id)
                if detail.get("coNguyenLieuCanTranh"):
                    return {
                        "reply": f"Món {detail['tenMon']} có nguyên liệu trong danh sách cần tránh của bạn. Hãy kiểm tra công thức và các lựa chọn thay thế trong Kho món.",
                        "suggestions": ["Gợi ý món từ tủ lạnh"],
                        "links": [{"label": "Mở Kho món ăn", "href": "#/dishes"}],
                        "dishes": [],
                    }
                return DichVuTroLyAI._tra_loi_cong_thuc(
                    {
                        "tenMon": detail["tenMon"],
                        "loaiChayMan": detail["loaiChayMan"],
                        "thoiGianNauPhut": detail.get("thoiGianNau"),
                        "calo": detail.get("calo"),
                        "nguyenLieu": [
                            f"{row['tenNguyenLieu']} ({row['soLuong']} {row['donVi']})"
                            for row in detail["ingredients"]
                        ],
                        "dungCu": detail["tools"],
                        "huongDanNau": detail.get("huongDanCheBien"),
                    }
                )
        if "tu lanh" in normalized and any(
            key in normalized for key in ("goi y", "nau gi", "nau duoc", "mon gi", "an gi")
        ):
            pantry = FirestorePantryRepository(self.client)
            result = pantry.suggestions(account_id)
            ready = result["readyNow"]
            almost = result["almostReady"]
            if ready:
                reply = (
                    "Các món có đủ nguyên liệu chính trong tủ lạnh: "
                    + ", ".join(item["tenMon"] for item in ready[:4])
                    + "."
                )
            elif almost:
                reply = (
                    "Có thể cân nhắc các món còn thiếu ít nguyên liệu chính: "
                    + "; ".join(
                        f"{item['tenMon']} (cần thêm {', '.join(item['conThieu'])})"
                        for item in almost[:4]
                    )
                    + "."
                )
            else:
                reply = "Hiện chưa có món phù hợp từ nguyên liệu trong tủ lạnh. Bạn có thể thêm nguyên liệu hoặc mở Kho món."
            favorites = (
                set(pantry.preferences(account_id, "legacy_MonYeuThich"))
                if ready or almost
                else set()
            )
            cards = [
                item
                | {
                    "thoiGianNauPhut": item.get("thoiGianNau"),
                    "yeuThich": item["maMon"] in favorites,
                }
                for item in (ready or almost)[:4]
            ]
            return {
                "reply": reply,
                "suggestions": ["Mở Tủ lạnh", "Lập thực đơn"],
                "links": [
                    {"label": "Mở Tủ lạnh", "href": "#/pantry"},
                    {"label": "Mở Kho món ăn", "href": "#/dishes"},
                ],
                "dishes": DichVuTroLyAI._the_mon_nhanh(cards),
            }
        return None
