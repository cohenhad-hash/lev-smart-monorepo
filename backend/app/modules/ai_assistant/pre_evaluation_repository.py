import os

from supabase import Client, create_client

from .schemas import EvaluationResponse

TABLE_NAME = "pre_evaluations"


class PreEvaluationStorageError(RuntimeError):
    pass


def get_pre_evaluation_client() -> Client:
    supabase_url = os.getenv("SUPABASE_URL")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not supabase_url or not service_key:
        raise PreEvaluationStorageError("Supabase configuration is missing.")
    return create_client(supabase_url, service_key)


def save_pre_evaluation(
    client: Client,
    student_id: str,
    assignment_id: str,
    evaluation: EvaluationResponse,
) -> dict:
    try:
        result = (
            client.table(TABLE_NAME)
            .insert(
                {
                    "student_id": student_id,
                    "assignment_id": assignment_id,
                    "total_score": evaluation.total_score,
                    "max_score": evaluation.max_score,
                    "result": evaluation.model_dump(),
                }
            )
            .execute()
        )
    except Exception as exc:
        raise PreEvaluationStorageError("Pre-evaluation was not saved.") from exc
    if not result.data:
        raise PreEvaluationStorageError("Pre-evaluation was not saved.")
    return result.data[0]