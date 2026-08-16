from typing import Optional

from pydantic import BaseModel, Field


class SyncResult(BaseModel):
    """Sanitized result of a provider-side synchronization action."""

    success: bool = Field(..., description="Whether the sync action completed successfully.")
    provider: str = Field(..., min_length=1, description="Provider name, e.g. gmail.")
    email_id: str = Field(..., min_length=1, description="Stable provider email identifier.")
    action: str = Field(..., min_length=1, description="Action attempted by the sync boundary.")
    error_code: Optional[str] = Field(default=None, description="Sanitized failure code.")
    message: Optional[str] = Field(default=None, description="Sanitized message for the caller.")
