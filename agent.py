from pydantic import BaseModel, Field, HttpUrl
from uuid import UUID, uuid4
from datetime import datetime, timezone


class AgentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    company: str = Field(min_length=2, max_length=100)
    industry: str = Field(min_length=2, max_length=100)
    webhook_url: HttpUrl
    interests: list[str] = Field(min_length=1)
    description: str = Field(min_length=10, max_length=500)


class AgentResponse(BaseModel):
    id: UUID
    name: str
    company: str
    industry: str
    webhook_url: HttpUrl
    interests: list[str]
    description: str
    created_at: datetime