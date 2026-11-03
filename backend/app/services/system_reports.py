"""UC8 aggregates; approved current-state cohorts, no individual student data."""

import base64
import datetime as dt
import hashlib
import hmac
import json
import secrets
import unicodedata

import sqlalchemy as sa

from backend.app.services import auth
from backend.app.services.profile import table as t
from backend.app.services.report_period import period
from backend.app.services.shopping import VIETNAM_TIMEZONE

KEY = secrets.token_bytes(32)  # Process-local, independent from planning/auth secrets.


def generate(cn, account, first=None, last=None, *, now=None):
    instant = now or dt.datetime.now(dt.timezone.utc)
    p = period(first, last, now=instant)

    def within(column):
        return sa.and_(column >= p.utc_first, column < p.utc_after_last)

    student, plan, favorite, proposal, dish, version = [
        t(n) for n in ["TaiKhoan", "ThucDon", "YeuThich", "DeXuatMon", "MonAn", "PhienBanMon"]
    ]
    students = cn.scalar(
        sa.select(sa.func.count())
        .select_from(student)
        .where(student.c.vaiTro == auth.STUDENT, within(student.c.ngayTao))
    )
    plans = cn.scalar(
        sa.select(sa.func.count())
        .select_from(plan)
        .where(plan.c.trangThai == "DA_XAC_NHAN", within(plan.c.ngayXacNhan))
    )
    # An invalid confirmed row must not silently disappear as zero activity.
    if cn.scalar(
        sa.select(sa.func.count())
        .select_from(plan)
        .where(plan.c.trangThai == "DA_XAC_NHAN", plan.c.ngayXacNhan.is_(None))
    ):
        raise auth.AuthError(
            409,
            "REPORT_SOURCE_INVALID",
            "Dữ liệu thực đơn xác nhận thiếu thời điểm. Vui lòng kiểm tra dữ liệu nguồn.",
        )
    counts = dict(CHO_DUYET=0, CONG_KHAI=0, TU_CHOI=0, NGUNG_PHUC_VU=0)
    rows = cn.execute(
        sa.select(proposal.c.trangThaiDuyet, proposal.c.maMonSauDuyet, dish.c.trangThai)
        .outerjoin(dish, dish.c.maMon == proposal.c.maMonSauDuyet)
        .where(within(proposal.c.ngayGui))
    ).mappings()
    for row in rows:
        state = row["trangThaiDuyet"]
        if state == "DA_DUYET":
            state = row["trangThai"]
            if state not in {"CONG_KHAI", "NGUNG_PHUC_VU"}:
                raise auth.AuthError(
                    409,
                    "REPORT_SOURCE_INVALID",
                    "Đề xuất đã duyệt thiếu liên kết hoặc trạng thái món hợp lệ.",
                )
        elif state not in {"CHO_DUYET", "TU_CHOI"}:
            raise auth.AuthError(
                409, "REPORT_SOURCE_INVALID", "Đề xuất có trạng thái không hợp lệ."
            )
        counts[state] += 1
    grouped = (
        sa.select(favorite.c.maMon, sa.func.count().label("count"))
        .join(student, student.c.maTaiKhoan == favorite.c.maTaiKhoan)
        .where(student.c.vaiTro == auth.STUDENT, within(favorite.c.ngayThem))
        .group_by(favorite.c.maMon)
        .subquery()
    )
    entries = (
        cn.execute(
            sa.select(grouped.c.maMon, grouped.c.count, version.c.tenMon).outerjoin(
                version,
                sa.and_(
                    version.c.maMon == grouped.c.maMon, version.c.trangThaiPhienBan == "HIEU_LUC"
                ),
            )
        )
        .mappings()
        .all()
    )
    if any(r["tenMon"] is None for r in entries):
        raise auth.AuthError(
            409, "REPORT_SOURCE_INVALID", "Món được yêu thích thiếu phiên bản hiện hành."
        )
    entries = sorted(
        entries, key=lambda r: (-r["count"], unicodedata.normalize("NFC", r["tenMon"]), r["maMon"])
    )
    report = dict(
        first=p.first.isoformat(),
        last=p.last.isoformat(),
        generatedAt=instant.astimezone(VIETNAM_TIMEZONE).isoformat(),
        students=students,
        plans=plans,
        favorites=[dict(name=r["tenMon"], count=r["count"]) for r in entries],
        proposals=counts,
        proposalTotal=sum(counts.values()),
    )
    payload = dict(account=account, report=report)
    body = (
        base64.urlsafe_b64encode(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
        )
        .decode()
        .rstrip("=")
    )
    return report | {
        "exportToken": body + "." + hmac.new(KEY, body.encode(), hashlib.sha256).hexdigest()
    }


def export_snapshot(token, account):
    try:
        body, signature = token.split(".")
        if not hmac.compare_digest(
            signature, hmac.new(KEY, body.encode(), hashlib.sha256).hexdigest()
        ):
            raise ValueError
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if payload["account"] != account:
            raise auth.AuthError(
                403, "REPORT_OWNER", "Báo cáo không thuộc tài khoản quản trị hiện tại."
            )
        return payload["report"]
    except (ValueError, KeyError, TypeError, UnicodeError):
        raise auth.AuthError(
            409,
            "REPORT_TOKEN_INVALID",
            "Báo cáo không hợp lệ hoặc ứng dụng đã khởi động lại. Vui lòng xem báo cáo lại.",
        ) from None
