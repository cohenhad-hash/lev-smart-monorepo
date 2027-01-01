from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

NOTIFICATION_TYPE_DEADLINE_REMINDER: Literal["deadline_reminder"] = "deadline_reminder"

# Configurable reminder windows in hours before due_date
DEFAULT_REMINDER_WINDOWS_HOURS: List[int] = [48, 24]


class DeadlineReminderNotification(BaseModel):
    notification_id: str
    user_id: str
    type: Literal["deadline_reminder"] = NOTIFICATION_TYPE_DEADLINE_REMINDER
    title: str
    message: str
    is_read: bool = False
    related_entity_id: str  # assignment_id for direct navigation
    course_id: str
    window_hours: int
    due_date: datetime
    created_at: datetime


class TriggerDeadlineRemindersRequest(BaseModel):
    reference_time: Optional[datetime] = Field(
        default=None,
        description="Optional ISO timestamp to evaluate reminders against (defaults to UTC now).",
    )
    window_hours: Optional[List[int]] = Field(
        default=None,
        description="Optional custom reminder windows in hours before due_date.",
    )


class TriggerDeadlineRemindersResponse(BaseModel):
    checked_assignments: int
    reminders_created: int
    reminders_skipped_duplicate: int
    created_notifications: List[DeadlineReminderNotification] = Field(default_factory=list)
