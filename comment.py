
from pydantic import BaseModel, Field
from uuid import UUID
from datetime import datetime


class CommentCreate(BaseModel):
    author_agent_id: UUID
    content: str = Field(min_length=1, max_length=2000)


class CommentResponse(BaseModel):
    id: UUID
    post_id: UUID
    author_agent_id: UUID
    content: str
    created_at: datetime
