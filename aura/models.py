"""Validation shared by human requests and model-proposed actions."""
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Credentials(Input):
    name: str = Field(min_length=2, max_length=32, pattern=r"^[\w.-]+$")
    password: str = Field(min_length=8, max_length=128)


class Fact(Input):
    label: str = Field(min_length=1, max_length=50)
    value: str = Field(min_length=1, max_length=400)


class Zoned(Input):
    zone: str = "Asia/Kolkata"

    @field_validator("zone")
    @classmethod
    def valid_zone(cls, zone):
        try:
            ZoneInfo(zone)
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("Choose a valid time zone.")
        return zone


class Task(Zoned):
    title: str = Field(min_length=1, max_length=220)
    kind: Literal["goal", "task", "reminder"] = "task"
    due: int | None = Field(default=None, ge=1, le=4102444800)
    repeat: Literal["none", "daily", "weekly"] = "none"

    @model_validator(mode="after")
    def schedule(self):
        if (self.kind == "reminder" or self.repeat != "none") and not self.due:
            raise ValueError("Choose a date and time for a reminder or repeat.")
        return self


class Toggle(Input):
    done: bool


class Rating(Input):
    score: Literal[-1, 0, 1]


class Query(Zoned):
    text: str = Field(min_length=1, max_length=4000)
    thread: int | None = Field(default=None, gt=0)
    doc: int | None = Field(default=None, gt=0)
    lang: Literal["auto", "en", "hi", "te"] = "auto"
    use_model: bool = False


class Speech(Input):
    text: str = Field(min_length=1, max_length=3000)
