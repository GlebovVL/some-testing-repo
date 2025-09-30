import uuid
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field
from typing_extensions import Self


class TaskStatus(str, Enum):
    """Task statuses"""

    PENDING: str = "pending"
    PROCESSING: str = "processing"
    COMPLETED: str = "completed"
    FAILED: str = "failed"


class GenerateRequest(BaseModel):
    """Request model for the generation endpoint."""

    product_description: str = Field(..., description="Raw text description of the product.")
    target_audience: Literal["budget", "medium", "premium"] = Field(
        ..., description="Target audience for the product card."
    )
    style_preference: Literal["minimalist", "tech"] = Field(..., description="Desired style.")
    target_marketplaces: Literal["ozon", "wildberries", "yandex"] = Field(..., description="Target marketplace.")
    image_upload: bytes | None = Field(None, description="Uploaded product image file.")


class GenerateResponse(BaseModel):
    """Response model for the generation endpoint."""

    job_id: str = Field(..., description="Unique identifier for the generation job.")
    status: TaskStatus = Field(..., description="Initial status of the job.")

    @classmethod
    def create(cls: type[Self]) -> Self:
        """Create a new task response with a unique ID."""
        return cls(job_id=str(uuid.uuid4()))


class FinalResult(BaseModel):
    """Model for the final generated content."""

    title: str
    description: str
    image_b64: str
