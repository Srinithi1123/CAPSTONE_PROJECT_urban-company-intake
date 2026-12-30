import re
from datetime import datetime, timezone
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

CategoryLiteral = Literal[
    "ac_repair",
    "plumbing",
    "electrical",
    "cleaning",
    "salon",
    "appliance_repair",
]
PriorityLiteral = Literal["urgent", "normal", "low"]
StatusLiteral = Literal["open", "in_progress", "done"]

UTC_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
PIN_PATTERN = re.compile(r"^[1-9][0-9]{5}$")


class RequestCreate(BaseModel):
    customer_id: str = Field(..., min_length=1, max_length=20)
    message: str = Field(..., min_length=5, max_length=500)
    pin_code: str
    created_at: Optional[str] = None

    @field_validator("pin_code")
    @classmethod
    def validate_pin(cls, v: str) -> str:
        if not isinstance(v, str) or not PIN_PATTERN.match(v):
            raise ValueError("pin_code must be 6 digits and not start with 0")
        return v

    @field_validator("created_at")
    @classmethod
    def validate_created_at(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if not UTC_PATTERN.match(v):
            raise ValueError("created_at must match YYYY-MM-DDTHH:MM:SSZ")
        datetime.strptime(v, "%Y-%m-%dT%H:%M:%SZ")
        return v


class RequestUpdate(BaseModel):
    status: StatusLiteral
    category: Optional[CategoryLiteral] = None
    priority: Optional[PriorityLiteral] = None
    draft_reply: Optional[str] = Field(default=None, min_length=1, max_length=300)


class RequestOut(BaseModel):
    id: int
    customer_id: str
    message: str
    pin_code: str
    status: StatusLiteral
    created_at: str
    category: Optional[CategoryLiteral] = None
    priority: Optional[PriorityLiteral] = None
    draft_reply: Optional[str] = None


class RequestListOut(BaseModel):
    total: int
    items: List[RequestOut]


class TriageIn(BaseModel):
    message: str = Field(..., min_length=5, max_length=500)


class TriageOut(BaseModel):
    category: CategoryLiteral
    priority: PriorityLiteral
    draft_reply: str = Field(..., min_length=1, max_length=300)
    provider: str
