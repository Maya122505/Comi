"""Visibility is independent of moderation status; never trust a client owner ID."""

import sqlalchemy as sa

from backend.app.services.profile import table as t


def visible(dish, account):
    source = t("DeXuatMon")
    own = sa.exists(
        sa.select(source.c.maDeXuat).where(
            source.c.maDeXuat == dish.c.maDeXuatNguon, source.c.maNguoiGui == account
        )
    )
    return sa.or_(dish.c.trangThai == "CONG_KHAI", sa.and_(dish.c.trangThai == "RIENG_TU", own))


def visible_catalog(item, account):
    source = t("DeXuatMon")
    own = sa.exists(
        sa.select(source.c.maDeXuat).where(
            source.c.maDeXuat == item.c.maDeXuatNguon, source.c.maNguoiGui == account
        )
    )
    return sa.or_(item.c.trangThai == "DANG_SU_DUNG", sa.and_(item.c.trangThai == "RIENG_TU", own))
