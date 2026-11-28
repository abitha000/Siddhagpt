from typing import Literal
from pydantic import BaseModel, Field

SourceType = Literal[
    "textbook", "classical_text", "syllabus", "research_paper", "manual", "other"
]
RightsStatus = Literal[
    "public_domain", "licensed", "permission_granted", "restricted", "unknown"
]
PageReviewStatus = Literal["pending", "needs_review", "verified", "rejected"]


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


class SourceVersionRegistration(BaseModel):
    version_label: str = Field(default="original", min_length=1, max_length=120)
    file_sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")
    page_count: int = Field(ge=1, le=100000)


class SourceVersionResult(BaseModel):
    source_version_id: str
    ingestion_status: Literal["registered"] = "registered"


class OCRPageInput(BaseModel):
    page_number: int = Field(ge=1)
    ocr_text: str = Field(max_length=200000)
    extraction_method: str = Field(default="tesseract-tam-eng", max_length=100)
    page_metadata: dict = Field(default_factory=dict)


class OCRPageBatch(BaseModel):
    pages: list[OCRPageInput] = Field(min_length=1, max_length=20)


class OCRPageBatchResult(BaseModel):
    saved: int
    review_status: Literal["needs_review"] = "needs_review"


class PageReviewInput(BaseModel):
    review_status: PageReviewStatus
    final_text: str | None = Field(default=None, max_length=200000)
    reviewed_by: str = Field(min_length=1, max_length=200)
    review_notes: str | None = Field(default=None, max_length=4000)


class PageReviewResult(BaseModel):
    page_id: str
    review_status: PageReviewStatus
