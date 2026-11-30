from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(APIModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    display_name: str = Field(default="", max_length=150)


class LoginRequest(APIModel):
    email: EmailStr
    password: str


class TokenResponse(APIModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(APIModel):
    id: UUID
    email: EmailStr
    display_name: str
    role: str = "user"


class SourceCreate(APIModel):
    kind: str
    name: str = Field(min_length=1, max_length=255)
    uri: str = ""
    config: dict[str, Any] = Field(default_factory=dict)


class SourceResponse(APIModel):
    id: UUID
    kind: str
    name: str
    uri: str
    config: dict[str, Any]
    status: str
    last_synced_at: datetime | None = None
    created_at: datetime


class DocumentResponse(APIModel):
    id: UUID
    title: str
    uri: str
    mime_type: str
    checksum: str
    status: str
    metadata: dict[str, Any] = Field(default_factory=dict, alias="metadata_")
    created_at: datetime


class IngestJobResponse(APIModel):
    id: UUID
    source_id: UUID | None
    status: str
    progress: int
    error: str | None
    result: dict[str, Any]
    created_at: datetime
    completed_at: datetime | None


class ChatRequest(APIModel):
    message: str = Field(min_length=1, max_length=20_000)
    conversation_id: UUID | None = None


class Citation(APIModel):
    document_id: UUID
    chunk_id: UUID
    title: str
    uri: str
    excerpt: str
    score: float


class ChatResponse(APIModel):
    conversation_id: UUID
    message: str
    citations: list[Citation]
    route: list[str]
    provider: str


class SearchRequest(APIModel):
    query: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=10, ge=1, le=50)
    hybrid: bool = True


class MemoryCreate(APIModel):
    key: str = Field(min_length=1, max_length=200)
    value: str = Field(min_length=1, max_length=20_000)
    confidence: float = Field(default=1.0, ge=0, le=1)


class MemoryResponse(APIModel):
    id: UUID
    key: str
    value: str
    confidence: float
