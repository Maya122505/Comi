"""Đường import tương thích cho migration 0020 đã phát hành.

Runtime mới dùng dung_chung/cong_thuc/noi_dung.py. Giữ file nhỏ này để
không sửa nội dung migration cũ và không làm hỏng việc Alembic đọc revision.
"""

from backend.app.dung_chung.cong_thuc.noi_dung import FIELDS as FIELDS
from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc


def fields(body):
    return NoiDungCongThuc.cac_truong(body)
