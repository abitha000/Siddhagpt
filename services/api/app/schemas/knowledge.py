from typing import Literal
from pydantic import BaseModel, Field


SourceType = Literal[
    "textbook", "classical_text", "syllabus", "research_paper", "manual", "other"
]
RightsStatus = Literal[
    "public_domain", "licensed", "permission_granted", "restricted", "unknown"
]


class SourceRegistration(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    source_type: SourceType
    language_code: str = Field(default="ta", min_length=2, max_length=12)
    author: str | None = Field(default=None, max_length=500)
    publisher: str | None = Field(default=None, max_length=500)
    edition: str | None = Field(default=None, max_length=200)
    publication_year: int | None = Field(default=None, ge=1000, le=2200)
    isbn: str | None = Field(default=None, max_length=32)
    rights_status: RightsStatus = "unknown"
    rights_notes: str | None = Field(default=None, max_length=4000)


class SourceRegistrationResult(BaseModel):
    source_id: str
    ingestion_status: Literal["registered"] = "registered"
    message: str = "Source registered. File ingestion has not started."
