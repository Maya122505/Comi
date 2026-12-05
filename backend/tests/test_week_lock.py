import datetime as dt

import pytest

from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.sinh_vien.thuc_don.dich_vu import DichVuThucDon


def test_current_week_is_open_for_writes():
    DichVuThucDon.kiem_tra_tuan_chua_khoa(DichVuThucDon.dau_tuan())


def test_previous_week_is_locked():
    previous_week = DichVuThucDon.dau_tuan() - dt.timedelta(days=7)
    with pytest.raises(AuthError) as error:
        DichVuThucDon.kiem_tra_tuan_chua_khoa(previous_week)
    assert error.value.status == 409
    assert error.value.code == "WEEK_LOCKED"


def test_previous_week_string_is_locked():
    previous_week = DichVuThucDon.dau_tuan() - dt.timedelta(days=7)
    with pytest.raises(AuthError) as error:
        DichVuThucDon.kiem_tra_tuan_chua_khoa(previous_week.isoformat())
    assert error.value.code == "WEEK_LOCKED"
