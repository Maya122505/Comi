import datetime as dt
from decimal import Decimal
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.quan_tri_vien.bao_cao.dich_vu import _tien_nguyen
from backend.app.sinh_vien.di_cho.dich_vu import DichVuDiCho
from backend.app.sinh_vien.kho_nguyen_lieu.dinh_tuyen import (
    ConsumeMealBody,
    post_consume_meal,
)
from backend.app.sinh_vien.lap_thuc_don.dich_vu import DichVuLapThucDon
from backend.app.sinh_vien.lap_thuc_don.dinh_tuyen import Generate
from backend.app.sinh_vien.thong_ke.dich_vu import DichVuThongKe
from backend.app.sinh_vien.thuc_don.dich_vu import (
    MAX_EAT_OUT_AMOUNT,
    DichVuThucDon,
)
from backend.app.sinh_vien.thuc_don.dinh_tuyen import EatOutBody

MAX_MONEY = 999999999999999999
START = dt.date(2026, 12, 7)


@pytest.mark.parametrize("value", [1.5, "1000", Decimal("1000"), True, -1, MAX_MONEY + 1])
def test_eatout_request_requires_database_compatible_integer(value):
    with pytest.raises(ValidationError):
        EatOutBody(ngayAn=START, loaiBua="TRUA", chiPhi=value)


def test_eatout_request_accepts_maximum_database_integer():
    body = EatOutBody(ngayAn=START, loaiBua="TRUA", chiPhi=MAX_MONEY)
    assert body.chiPhi == MAX_MONEY


@pytest.mark.parametrize("value", [1.5, "1000", Decimal("1000"), True, -1, MAX_MONEY + 1])
def test_preview_total_requires_database_compatible_integer(value):
    with pytest.raises(ValidationError):
        Generate(
            start=START,
            meals=[{"date": START, "loaiBua": "TRUA"}],
            eatOutTotal=value,
        )


@pytest.mark.parametrize("value", [Decimal("1.5"), Decimal("-1"), Decimal("NaN"), Decimal("Infinity")])
def test_eatout_service_rejects_non_integer_or_non_finite_money_before_database(value):
    service = DichVuThucDon(Mock())
    with pytest.raises(AuthError) as error:
        service.luu_an_ngoai(1, START, "TRUA", value)
    assert error.value.code == "INVALID_EATOUT_AMOUNT"


def test_eatout_service_rejects_money_above_database_limit_before_database():
    service = DichVuThucDon(Mock())
    with pytest.raises(AuthError) as error:
        service.luu_an_ngoai(1, START, "TRUA", MAX_EAT_OUT_AMOUNT + 1)
    assert error.value.code == "INVALID_EATOUT_AMOUNT"


def test_preview_eatout_total_is_derived_from_detail_rows():
    assert DichVuLapThucDon.tong_tien_an_ngoai([]) == Decimal(0)
    assert DichVuLapThucDon.tong_tien_an_ngoai(
        [{"chiPhi": 12000}, {"chiPhi": Decimal("8000")}]
    ) == Decimal(20000)


def test_preview_rejects_eatout_total_without_detail_rows():
    with pytest.raises(AuthError) as error:
        DichVuLapThucDon.xac_nhan_tong_tien_an_ngoai(12000, [])
    assert error.value.code == "STALE_PREVIEW"


def test_confirmed_plan_budget_helper_uses_snapshot_not_profile_budget():
    connection = Mock()
    connection.scalar.return_value = Decimal("840000")
    service = DichVuThucDon(connection)
    service._ngan_sach_tuan_hien_tai = Mock(return_value=Decimal("1200000"))

    assert service._ngan_sach_da_chot(1, 99) == Decimal("840000")
    service._ngan_sach_tuan_hien_tai.assert_not_called()
    connection.scalar.assert_called_once()


def test_shopping_history_never_reprices_zero_snapshot_from_current_catalog():
    source = {
        "maNguyenLieu": 7,
        "kyHieuDonViChot": "kg",
        "soLuongChot": Decimal("1"),
        "thanhTienChot": Decimal("0"),
    }
    current_ingredients = {7: {"giaThamChieu": Decimal("999999")}}
    assert DichVuDiCho._gia_goc_nguon(source, current_ingredients, {"kg": 1}, {}) == Decimal(0)


def test_legacy_consume_meal_endpoint_is_disabled():
    with pytest.raises(AuthError) as error:
        post_consume_meal(Mock(), ConsumeMealBody(dishIds=[101]))
    assert error.value.code == "LEGACY_ENDPOINT_DISABLED"


def test_reports_keep_large_money_exact_without_float_conversion():
    value = Decimal("9007199254740993")
    assert _tien_nguyen(value) == 9007199254740993


def test_statistics_remaining_budget_includes_grocery_and_eatout_actuals():
    assert DichVuThongKe.ngan_sach_con_lai("500000", "54000", "85000") == Decimal("361000")
    assert DichVuThongKe.ngan_sach_con_lai("500000", None, "85000") == Decimal("415000")
