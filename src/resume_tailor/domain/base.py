"""Shared building blocks for the domain types."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

YearMonth = Annotated[str, Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
AchievementIds = Annotated[list[str], Field(min_length=1)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
