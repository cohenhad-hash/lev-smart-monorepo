from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    QUEUED = "Queued"
    PROCESSING = "Processing"
    RETRYING = "Retrying"
    COMPLETED = "Completed"
    FAILED = "Failed"


class NotificationJob(BaseModel):
    job_id: str = Field(default_factory=lambda: str(uuid4()))
    notification_type: str
    payload: Dict[str, Any]
    idempotency_key: Optional[str] = None
    status: JobStatus = JobStatus.QUEUED
    attempts: int = 0
    max_attempts: int = 3
    last_error: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def mark_status(self, new_status: JobStatus, error: Optional[str] = None) -> None:
        self.status = new_status
        self.updated_at = datetime.now(timezone.utc)
        if error is not None:
            self.last_error = error


class DeadLetterEntry(BaseModel):
    job: NotificationJob
    failure_reason: str
    failed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class EnqueueNotificationRequest(BaseModel):
    notification_type: str
    payload: Dict[str, Any]
    idempotency_key: Optional[str] = None
    max_attempts: int = Field(default=3, ge=1)


class EnqueueNotificationResponse(BaseModel):
    job_id: str
    status: JobStatus
    deduplicated: bool = False
    message: str


class QueueMetricsResponse(BaseModel):
    queued_count: int
    processing_count: int
    completed_count: int
    retried_count: int
    failed_dlq_count: int
    deduplicated_count: int
    dlq_items: List[DeadLetterEntry] = Field(default_factory=list)
