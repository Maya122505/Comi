"""Unit tests for blocking meal edits when DotMua already has purchased ingredients."""

from datetime import date
from decimal import Decimal
from unittest.mock import Mock

import pytest
import sqlalchemy as sa

from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.sinh_vien.thuc_don import dich_vu as menus


def _setup_sqlite():
    engine = sa.create_engine("sqlite:///:memory:")
    md = sa.MetaData()
    sa.Table(
        "ThucDon",
        md,
        sa.Column("maThucDon", sa.Integer, primary_key=True),
        sa.Column("maTaiKhoan", sa.Integer),
    )
    sa.Table(
        "BuaAn",
        md,
        sa.Column("maBuaAn", sa.Integer, primary_key=True),
        sa.Column("maThucDon", sa.Integer),
        sa.Column("maDotMua", sa.Integer),
        sa.Column("ngayAn", sa.String),
        sa.Column("loaiBua", sa.String),
        sa.Column("daNau", sa.Boolean),
        sa.Column("heSoNauGop", sa.Integer),
    )
    sa.Table(
        "NguyenLieuKeHoach",
        md,
        sa.Column("maBuaAn", sa.Integer),
        sa.Column("maPhienBan", sa.Integer),
        sa.Column("maNguyenLieu", sa.String),
    )
    sa.Table(
        "NguyenLieuDot",
        md,
        sa.Column("maDotMua", sa.Integer),
        sa.Column("maNguyenLieu", sa.String),
        sa.Column("daMua", sa.Boolean),
    )
    sa.Table(
        "MonTrongBua", md, sa.Column("maBuaAn", sa.Integer), sa.Column("maPhienBan", sa.Integer)
    )
    sa.Table("PhienBanMon", md, sa.Column("maPhienBan", sa.Integer, primary_key=True))
    md.create_all(engine)
    return (engine, md)


def test_blocks_when_dot_mua_has_purchased_ingredient(monkeypatch):
    engine, md = _setup_sqlite()
    current_week = menus.DichVuThucDon.dau_tuan()
    monkeypatch.setattr(menus.DichVuThucDon, "lay_bang", lambda name: md.tables[name])
    monkeypatch.setattr(menus.DichVuThucDon, "khoa_tai_khoan", lambda *a, **kw: None)
    with engine.begin() as cn:
        cn.execute(md.tables["ThucDon"].insert().values(maThucDon=1, maTaiKhoan=10))
        cn.execute(
            md.tables["BuaAn"]
            .insert()
            .values(
                maBuaAn=100,
                maThucDon=1,
                maDotMua=50,
                ngayAn=current_week,
                loaiBua="TRUA",
                daNau=False,
                heSoNauGop=1,
            )
        )
        cn.execute(
            md.tables["NguyenLieuKeHoach"]
            .insert()
            .values(maBuaAn=100, maPhienBan=200, maNguyenLieu="NL01")
        )
        cn.execute(
            md.tables["NguyenLieuDot"].insert().values(maDotMua=50, maNguyenLieu="NL01", daMua=True)
        )
        service = menus.DichVuThucDon(cn)
        for fn, args in [
            (service.bo_bua, (10, 100)),
            (service.doi_mon_theo_kho, (10, 100, 999)),
            (service.mon_thay_the_trong_bua, (10, 100, 200)),
            (service.doi_mon_trong_bua, (10, 100, 200, 201)),
            (service.bo_mon_trong_bua, (10, 100, 200)),
        ]:
            with pytest.raises(AuthError) as exc:
                fn(*args)
            assert exc.value.status == 409
            assert exc.value.code == "MEAL_INGREDIENTS_PURCHASED"
            assert "Đã mua" in exc.value.message


def test_allows_check_when_no_purchased_ingredient_for_meal(monkeypatch):
    engine, md = _setup_sqlite()
    monkeypatch.setattr(menus.DichVuThucDon, "lay_bang", lambda name: md.tables[name])
    with engine.begin() as cn:
        cn.execute(
            md.tables["BuaAn"].insert().values(maBuaAn=100, maThucDon=1, maDotMua=50, daNau=False)
        )
        cn.execute(
            md.tables["NguyenLieuKeHoach"]
            .insert()
            .values(maBuaAn=100, maPhienBan=200, maNguyenLieu="NL01")
        )
        # Another ingredient is purchased, not NL01
        cn.execute(
            md.tables["NguyenLieuDot"]
            .insert()
            .values(maDotMua=50, maNguyenLieu="NL01", daMua=False)
        )
        cn.execute(
            md.tables["NguyenLieuDot"].insert().values(maDotMua=50, maNguyenLieu="NL99", daMua=True)
        )
        menus.DichVuThucDon(cn)._kiem_tra_bua_chua_mua({"maBuaAn": 100, "maDotMua": 50}, "đổi món")


def test_cannot_skip_a_cooked_meal(monkeypatch):
    engine, md = _setup_sqlite()
    current_week = menus.DichVuThucDon.dau_tuan()
    monkeypatch.setattr(menus.DichVuThucDon, "lay_bang", lambda name: md.tables[name])
    monkeypatch.setattr(menus.DichVuThucDon, "khoa_tai_khoan", lambda *a, **kw: None)
    with engine.begin() as cn:
        cn.execute(md.tables["ThucDon"].insert().values(maThucDon=1, maTaiKhoan=10))
        cn.execute(
            md.tables["BuaAn"]
            .insert()
            .values(
                maBuaAn=100,
                maThucDon=1,
                ngayAn=current_week,
                loaiBua="TRUA",
                daNau=True,
                heSoNauGop=1,
            )
        )
        with pytest.raises(AuthError, match="MEAL_ALREADY_COOKED") as exc:
            menus.DichVuThucDon(cn).bo_bua(10, 100)
        assert exc.value.status == 409
        assert cn.scalar(sa.select(md.tables["BuaAn"].c.maBuaAn)) == 100


def test_batch_retry_does_not_apply_the_multiplier_again(monkeypatch):
    _, md = _setup_sqlite()
    monkeypatch.setattr(menus.DichVuThucDon, "lay_bang", lambda name: md.tables[name])
    monkeypatch.setattr(menus.DichVuThucDon, "khoa_tai_khoan", lambda *a, **kw: None)
    connection = Mock()
    connection.execute.return_value.mappings.return_value.one_or_none.return_value = {
        "maThucDon": 1,
        "ngayAn": menus.DichVuThucDon.dau_tuan(),
        "loaiBua": "TRUA",
        "heSoNauGop": 2,
    }
    assert menus.DichVuThucDon(connection).nau_gop(10, 100, 2, 1)["multiplier"] == 2
    assert connection.execute.call_count == 1
    assert connection.execute.call_args.args[0].is_select
    with pytest.raises(AuthError, match="STALE_MEAL"):
        menus.DichVuThucDon(connection).nau_gop(10, 100, 3, 1)
    assert connection.execute.call_count == 2


def test_can_reduce_batch_after_purchase_until_cooked(monkeypatch):
    monkeypatch.setattr(menus.DichVuThucDon, "khoa_tai_khoan", Mock())
    monkeypatch.setattr(menus.DichVuThucDon, "_ngan_sach_tuan_hien_tai", Mock())
    monkeypatch.setattr(menus.DichVuThucDon, "_kiem_tra_ngan_sach_thuc_don", Mock())
    sync = Mock()
    monkeypatch.setattr(menus.DichVuThucDon, "_dong_bo_dot_mua", sync)
    purchase_guard = Mock(side_effect=AuthError(409, "MEAL_INGREDIENTS_PURCHASED", "Đã mua"))
    monkeypatch.setattr(menus.DichVuThucDon, "_kiem_tra_bua_chua_mua", purchase_guard)
    connection = Mock()
    row = {
        "ngayAn": menus.DichVuThucDon.dau_tuan(),
        "loaiBua": "TRUA",
        "heSoNauGop": 2,
        "maDotMua": 50,
        "daNau": False,
    }
    connection.execute.return_value.mappings.return_value.one_or_none.return_value = row
    connection.execute.return_value.mappings.return_value.all.return_value = []
    assert menus.DichVuThucDon(connection).nau_gop(10, 100, 1, 2)["multiplier"] == 1
    purchase_guard.assert_not_called()
    sync.assert_called_once_with(50)
    row["daNau"] = True
    with pytest.raises(AuthError, match="MEAL_ALREADY_COOKED"):
        menus.DichVuThucDon(connection).nau_gop(10, 100, 1, 2)


def test_saved_plan_budget_checks_combined_total_after_updates(monkeypatch):
    day = date(2026, 11, 23)
    totals = Mock(return_value=(Decimal(100), Decimal(600)))
    monkeypatch.setattr(menus.DichVuThucDon, "_tong_ngan_sach_thuc_don", totals)
    menus.DichVuThucDon(None)._kiem_tra_ngan_sach_thuc_don(1, day, Decimal(700))
    totals.return_value = (Decimal(101), Decimal(601))
    with pytest.raises(AuthError, match="DAILY_BUDGET_EXCEEDED"):
        menus.DichVuThucDon(None)._kiem_tra_ngan_sach_thuc_don(1, day, Decimal(700))
    totals.return_value = (Decimal(100), Decimal(701))
    with pytest.raises(AuthError, match="WEEKLY_BUDGET_EXCEEDED"):
        menus.DichVuThucDon(None)._kiem_tra_ngan_sach_thuc_don(1, day, Decimal(700))
