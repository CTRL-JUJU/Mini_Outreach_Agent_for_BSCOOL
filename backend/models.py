from typing import Literal
from pydantic import BaseModel, field_validator


class Lead(BaseModel):
    company: str
    website: str
    location: str
    score: int
    score_reason: str
    email_subject: str
    email_body: str

    @field_validator("score")
    @classmethod
    def clamp(cls, v: int) -> int:
        return max(1, min(10, v))  # never crash on an out-of-range LLM score


class LeadList(BaseModel):
    leads: list[Lead]


class DecisionIn(BaseModel):
    company: str
    status: Literal["approved", "rejected"]
    email_subject: str
    email_body: str
    note: str = ""


class Decision(DecisionIn):
    edited: bool = False


class Candidate(BaseModel):
    company: str
    location: str
    what_they_sell: str
    why_fit: str


class CandidateList(BaseModel):
    candidates: list[Candidate]