from .evaluation_service import evaluate_assignment
from .file_processor import ProcessedAssignment
from .pre_evaluation_schemas import PreEvaluationResponse
from .schemas import EvaluationCriteria


async def run_pre_evaluation(
    assignment: ProcessedAssignment,
    assignment_description: str,
    criteria: list[EvaluationCriteria],
    assignment_id: str | None = None,
) -> PreEvaluationResponse:
    evaluation = await evaluate_assignment(
        assignment=assignment,
        assignment_description=assignment_description,
        criteria=criteria,
    )

    return PreEvaluationResponse(
        assignment_id=assignment_id,
        evaluation=evaluation,
    )

