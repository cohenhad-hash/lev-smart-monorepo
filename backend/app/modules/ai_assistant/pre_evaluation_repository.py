import os

from supabase import Client, create_client

from .schemas import EvaluationResponse

TABLE_NAME = "pre_evaluations"


class PreEvaluationStorageError(RuntimeError):
    pass


class PreEvaluationAuthError(RuntimeError):
    pass


def get_client_for_student(access_token: str) -> tuple[Client, str]:
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_ANON_KEY")
    if not supabase_url or not supabase_key:
        raise PreEvaluationStorageError("Supabase configuration is missing.")

    client = create_client(supabase_url, supabase_key)
    try:
        response = client.auth.get_user(access_token)
    except Exception as exc:
        raise PreEvaluationAuthError("Authentication is required.") from exc
    if response is None or response.user is None:
        raise PreEvaluationAuthError("Authentication is required.")

    client.postgrest.auth(access_token)
    return client, str(response.user.id)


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