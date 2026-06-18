from typing import Literal

from pydantic import BaseModel, Field


def _default_sources() -> list["NaiveSource"]:
    return []


class NaiveChatRequest(BaseModel):
    query: str


class NaiveSource(BaseModel):
    type: Literal["patient", "document"]
    label: str
    detail: str | None = None


class NaiveChatResponse(BaseModel):
    answer: str
    sources: list[NaiveSource] = Field(default_factory=_default_sources)
