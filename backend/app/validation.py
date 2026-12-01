"""Request boundaries matching existing SQL types; no new business limits."""

import datetime as dt
from typing import Annotated

from fastapi import Path
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

BIGINT_MAX = 9223372036854775807
Id = Annotated[int, Field(strict=True, gt=0, le=BIGINT_MAX)]
PathId = Annotated[int, Path(gt=0, le=BIGINT_MAX)]


class RequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("*", mode="after")
    @classmethod
    def valid_unicode(cls, value):
        text = value.get_secret_value() if isinstance(value, SecretStr) else value
        if isinstance(text, str):
            # JSON escaped lone surrogates are not valid database/password text.
            # Raise ValueError so Pydantic returns the normal redacted 422 response.
            try:
                text.encode("utf-8")
            except UnicodeError:
                raise ValueError("Invalid Unicode text") from None
        return value


def calendar_date_input(value):
    if isinstance(value, dt.datetime) or not isinstance(value, (str, dt.date)):
        raise ValueError("A calendar date is required, not a timestamp")
    if isinstance(value, str):
        try:
            parsed = dt.date.fromisoformat(value)
            if parsed.isoformat() != value:
                raise ValueError()
        except ValueError:
            raise ValueError("Date must use YYYY-MM-DD") from None
    return value
