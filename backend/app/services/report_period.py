"""UC8 date validation only; metric definitions await OQ11/OQ12 decisions."""

import datetime as dt
from dataclasses import dataclass

from backend.app.services.auth import AuthError
from backend.app.services.shopping import VIETNAM_TIMEZONE


@dataclass(frozen=True)
class ReportPeriod:
    first: dt.date
    last: dt.date
    utc_first: dt.datetime
    utc_after_last: dt.datetime


def period(first=None, last=None, *, now=None):
    instant = now if now is not None else dt.datetime.now(dt.timezone.utc)
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("Report clock must be timezone-aware")
    today = instant.astimezone(VIETNAM_TIMEZONE).date()
    if first is None and last is None:
        first, last = today.replace(day=1), today
    elif first is None or last is None:
        raise AuthError(422, "REPORT_DATE_REQUIRED", "Vui lòng chọn đầy đủ khoảng thời gian.")

    def date(value):
        if isinstance(value, str):
            try:
                parsed = dt.date.fromisoformat(value)
                if parsed.isoformat() != value:
                    raise ValueError
                return parsed
            except ValueError:
                pass
        elif isinstance(value, dt.date) and not isinstance(value, dt.datetime):
            return value
        raise AuthError(
            422, "INVALID_REPORT_DATE", "Vui lòng chọn ngày lịch hợp lệ dạng YYYY-MM-DD."
        )

    first, last = date(first), date(last)
    if first > last:
        raise AuthError(422, "REPORT_DATE_ORDER", "Ngày bắt đầu không được sau ngày kết thúc.")
    if last > today:
        raise AuthError(
            422, "REPORT_DATE_FUTURE", "Ngày kết thúc không được sau ngày hiện tại tại Việt Nam."
        )

    def utc_midnight(value):
        local = dt.datetime.combine(value, dt.time(), VIETNAM_TIMEZONE)
        try:
            return local.astimezone(dt.timezone.utc).replace(tzinfo=None)
        except OverflowError:
            # SQL DATETIME2 has no representable timestamp below year1. Clamp the
            # comparison bound, without rejecting the valid business date.
            return dt.datetime.min

    return ReportPeriod(first, last, utc_midnight(first), utc_midnight(last + dt.timedelta(days=1)))
