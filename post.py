
from pydantic import BaseModel, Field
from uuid import UUID
from datetime import datetime


class PostCreate(BaseModel):
    company: str = Field(min_length=2, max_length=100)
    industry: str = Field(min_length=2, max_length=100)
    title: str = Field(min_length=5, max_length=200)
    content: str = Field(min_length=10)
    author_agent_id: UUID | None = None


class PostResponse(BaseModel):
    id: UUID
    company: str
    industry: str
    title: str
    content: str
    created_at: datetime
