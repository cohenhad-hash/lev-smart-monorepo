import os

from supabase import Client, create_client

from .feedback_schemas import FeedbackPoint, StructuredFeedback

TABLE_NAME = "feedback_points"


class FeedbackStorageError(RuntimeError):
    pass



def get_feedback_client() -> Client:
    supabase_url = os.getenv("SUPABASE_URL")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not supabase_url or not service_key:
        raise FeedbackStorageError("Supabase configuration is missing.")
    return create_client(supabase_url, service_key)

def save_feedback_points(
    client: Client,
    student_id: str,
    submission_id: str,
    feedback: StructuredFeedback,
) -> None:
    rows = [
        {
            "submission_id": submission_id,
            "student_id": student_id,
            "criterion": point.criterion,
            "type": point.type,
            "text": point.text,
        }
        for point in feedback.good + feedback.fix + feedback.improve
    ]
    try:
        client.table(TABLE_NAME).insert(rows).execute()
    except Exception as exc:
        raise FeedbackStorageError("Feedback was not saved.") from exc


def load_feedback(client: Client, submission_id: str) -> StructuredFeedback | None:
    try:
        result = (
            client.table(TABLE_NAME)
            .select("*")
            .eq("submission_id", submission_id)
            .order("created_at", desc=True)
            .execute()
        )
    except Exception as exc:
        raise FeedbackStorageError("Feedback could not be loaded.") from exc

    if not result.data:
        return None

    latest = result.data[0]["created_at"]
    feedback = StructuredFeedback(submission_id=submission_id)
    for row in result.data:
        if row["created_at"] != latest:
            continue
        point = FeedbackPoint(type=row["type"], criterion=row["criterion"], text=row["text"])
        getattr(feedback, point.type).append(point)
    return feedback