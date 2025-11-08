from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict

from app.models import JobStatus


class FileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    mime: str
    size: int
    created_at: datetime


class FileUploadResponse(FileRead):
    path: str


class JobCreate(BaseModel):
    file_id: UUID


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: JobStatus
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class JobStatusResponse(JobRead):
    model_config = ConfigDict(from_attributes=True)

    file: FileRead
    artifacts: list["ArtifactRead"] = Field(default_factory=list)


class ArtifactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    path: str
    created_at: datetime


class ArtifactDownloadResponse(ArtifactRead):
    job_id: UUID


JobStatusResponse.model_rebuild()
