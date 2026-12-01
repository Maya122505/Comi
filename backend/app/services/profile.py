"""UC2 independent profile updates; same approved RC1, no DDL."""

import datetime as dt

import sqlalchemy as sa

from backend.app.models import metadata
from backend.app.services.auth import ACCOUNT, STUDENT, AuthError


def table(name):
    return metadata.tables["dbo." + name]


PROFILE = table("HoSoAnUong")
TOOLS = table("HoSoDungCu")
DAYS = table("NgayAnChay")
AVOID = table("NguyenLieuCanTranh")


def require_student(session):
    if session["vaiTro"] != STUDENT:
        raise AuthError(403, "STUDENT_REQUIRED", "Chức năng này dành cho tài khoản Sinh viên.")


def vegetarian_date(profile, date):
    """Saved date choice wins over the lunar default, in Vietnam civil time."""
    diet = profile["cheDoAn"]
    if diet == "CHAY_TRUONG":
        return True
    if diet != "CHAY_LINH_HOAT":
        return False
    key = date.isoformat() if isinstance(date, dt.date) else date
    if key in profile.get("ngayKhongAnChay", []):
        return False
    if key in profile.get("ngayAnChay", []):
        return True
    solar = dt.date.fromisoformat(key)
    if not 1900 <= solar.year <= 2100:
        raise AuthError(
            409,
            "LUNAR_RANGE",
            "Ngày ngoài miền lịch âm hỗ trợ. Vui lòng chọn rõ ngày ăn chay hoặc không ăn chay trước khi lập thực đơn.",
        )
    from lunar_vn import solar_to_lunar

    return solar_to_lunar(solar, time_zone=7).day in (1, 15)


def current(cn, account_id):
    # Keep parent and child reads coherent with account-serialized writers until transaction ends.
    cn.execute(
        sa.select(ACCOUNT.c.maTaiKhoan)
        .where(ACCOUNT.c.maTaiKhoan == account_id)
        .with_hint(ACCOUNT, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).one()
    profile = (
        cn.execute(sa.select(PROFILE).where(PROFILE.c.maTaiKhoan == account_id))
        .mappings()
        .one_or_none()
    )
    result = {
        "nganSachTuan": None,
        "soNguoiAn": 1,
        "cheDoAn": None,
        "ngayAnChay": [],
        "ngayKhongAnChay": [],
        "dungCu": [],
        "diUng": [],
        "khongMuonAn": [],
        "complete": False,
    }
    if profile is None:
        return result
    result.update(
        nganSachTuan=str(profile["nganSachTuan"]) if profile["nganSachTuan"] is not None else None,
        cheDoAn=profile["cheDoAn"],
        soNguoiAn=profile["soNguoiAn"],
    )
    key = profile["maHoSo"]
    for day in (
        cn.execute(
            sa.select(DAYS.c.ngayDuongLich, DAYS.c.anChay)
            .where(DAYS.c.maHoSo == key)
            .order_by(DAYS.c.ngayDuongLich)
        )
        .mappings()
        .all()
    ):
        result["ngayAnChay" if day["anChay"] else "ngayKhongAnChay"].append(
            day["ngayDuongLich"].isoformat()
        )
    tool = table("DungCu")
    result["dungCu"] = [
        dict(r)
        for r in cn.execute(
            sa.select(tool.c.maDungCu, tool.c.tenDungCu)
            .join(TOOLS, TOOLS.c.maDungCu == tool.c.maDungCu)
            .where(TOOLS.c.maHoSo == key)
            .order_by(tool.c.maDungCu)
        ).mappings()
    ]
    ing = table("NguyenLieu")
    for r in cn.execute(
        sa.select(ing.c.maNguyenLieu, ing.c.tenNguyenLieu, ing.c.trangThai, AVOID.c.loaiCanTranh)
        .join(AVOID, AVOID.c.maNguyenLieu == ing.c.maNguyenLieu)
        .where(AVOID.c.maHoSo == key)
        .order_by(ing.c.maNguyenLieu)
    ).mappings():
        result["diUng" if r["loaiCanTranh"] == "DI_UNG" else "khongMuonAn"].append(
            {k: r[k] for k in ("maNguyenLieu", "tenNguyenLieu", "trangThai")}
        )
    result["complete"] = bool(result["nganSachTuan"] and result["cheDoAn"] and result["dungCu"])
    return result


def lock_profile(cn, account_id):
    # One account lock serializes first-save creation and per-field writes without overwriting peers.
    cn.execute(
        sa.select(ACCOUNT.c.maTaiKhoan)
        .where(ACCOUNT.c.maTaiKhoan == account_id)
        .with_hint(ACCOUNT, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).one()
    key = cn.execute(
        sa.select(PROFILE.c.maHoSo).where(PROFILE.c.maTaiKhoan == account_id)
    ).scalar_one_or_none()
    if key is None:
        key = cn.execute(
            PROFILE.insert().values(maTaiKhoan=account_id, nganSachTuan=None, cheDoAn=None)
        ).inserted_primary_key[0]
    return key


def validate_ids(cn, name, key, ids):
    if len(ids) != len(set(ids)):
        raise AuthError(
            422, "DUPLICATE_SELECTION", "Danh sách có mục trùng lặp. Vui lòng kiểm tra lại."
        )
    if ids:
        obj = table(name)
        found = set(cn.execute(sa.select(obj.c[key]).where(obj.c[key].in_(ids))).scalars())
        if found != set(ids):
            raise AuthError(
                422,
                "INVALID_SELECTION",
                "Danh sách đã thay đổi hoặc có mục không hợp lệ. Vui lòng tải lại.",
            )


def save(cn, account_id, kind, payload):
    key = lock_profile(cn, account_id)
    if kind == "budget":
        values = {"nganSachTuan": payload["nganSachTuan"]}
        if payload.get("soNguoiAn") is not None:
            values["soNguoiAn"] = payload["soNguoiAn"]
        cn.execute(PROFILE.update().where(PROFILE.c.maHoSo == key).values(**values))
    elif kind == "tools":
        ids = payload["dungCu"]
        validate_ids(cn, "DungCu", "maDungCu", ids)
        cn.execute(TOOLS.delete().where(TOOLS.c.maHoSo == key))
        for value in ids:
            cn.execute(TOOLS.insert().values(maHoSo=key, maDungCu=value))
    elif kind == "diet":
        days = payload["ngayAnChay"] if payload["cheDoAn"] == "CHAY_LINH_HOAT" else []
        excluded = (
            payload.get("ngayKhongAnChay", []) if payload["cheDoAn"] == "CHAY_LINH_HOAT" else []
        )
        if set(days) & set(excluded):
            raise AuthError(422, "CONFLICTING_DAYS", "Một ngày không thể vừa chọn vừa bỏ ăn chay.")
        cn.execute(
            PROFILE.update().where(PROFILE.c.maHoSo == key).values(cheDoAn=payload["cheDoAn"])
        )
        cn.execute(DAYS.delete().where(DAYS.c.maHoSo == key))
        for day in sorted(set(days)):
            cn.execute(DAYS.insert().values(maHoSo=key, ngayDuongLich=day, anChay=True))
        for day in sorted(set(excluded)):
            cn.execute(DAYS.insert().values(maHoSo=key, ngayDuongLich=day, anChay=False))
    elif kind == "avoid":
        for group in ("diUng", "khongMuonAn"):
            validate_ids(cn, "NguyenLieu", "maNguyenLieu", payload[group])
        cn.execute(AVOID.delete().where(AVOID.c.maHoSo == key))
        for group, label in (("diUng", "DI_UNG"), ("khongMuonAn", "KHONG_MUON_AN")):
            for value in payload[group]:
                cn.execute(
                    AVOID.insert().values(maHoSo=key, maNguyenLieu=value, loaiCanTranh=label)
                )
    return current(cn, account_id)
