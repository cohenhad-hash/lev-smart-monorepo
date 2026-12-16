from .evaluation_service import evaluate_assignment
from .file_processor import ProcessedAssignment
from .pre_evaluation_repository import get_client_for_student, save_pre_evaluation
from .pre_evaluation_schemas import PreEvaluationResponse
from .schemas import EvaluationCriteria


async def run_pre_evaluation(
    assignment: ProcessedAssignment,
    assignment_description: str,
    criteria: list[EvaluationCriteria],
    assignment_id: str | None = None,
    access_token: str | None = None,
) -> PreEvaluationResponse:
    storage = None
    if access_token and assignment_id:
        storage = get_client_for_student(access_token)

    evaluation = await evaluate_assignment(
        assignment=assignment,
        assignment_description=assignment_description,
        criteria=criteria,
    )

    saved_row = None
    if storage:
        client, student_id = storage
        saved_row = save_pre_evaluation(client, student_id, assignment_id, evaluation)

    return PreEvaluationResponse(
        pre_evaluation_id=str(saved_row["id"]) if saved_row else None,
        assignment_id=assignment_id,
        created_at=saved_row["created_at"] if saved_row else None,
        saved=saved_row is not None,
        evaluation=evaluation,
    )