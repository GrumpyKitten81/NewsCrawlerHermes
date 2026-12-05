"""Strict model response schemas. Every input ID is checked by the caller."""

from pydantic import BaseModel, ConfigDict


class StrictResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Decision(StrictResponse):
    article_id: str
    relevant: bool


class EvaluationResponse(StrictResponse):
    evaluations: list[Decision]


class RefinementResponse(StrictResponse):
    kept_article_ids: list[str]


class ProbeResponse(StrictResponse):
    ok: bool
