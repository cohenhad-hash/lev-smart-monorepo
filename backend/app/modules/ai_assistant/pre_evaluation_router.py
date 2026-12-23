import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .evaluation_service import EvaluationConfigurationError, EvaluationProviderError
from .file_processor import FileProcessingError, process_assignment_file
from .pre_evaluation_repository import PreEvaluationAuthError, PreEvaluationStorageError
from .pre_evaluation_schemas import PreEvaluationResponse
from .pre_evaluation_service import run_pre_evaluation
from .schemas import EvaluationCriteria

router = APIRouter(prefix="/api/ai", tags=["AI Pre-Evaluation"])
bearer_auth = HTTPBearer(auto_error=False)


def parse_criteria(criteria_json: str) -> list[EvaluationCriteria]:
    try:
        data = json.loads(criteria_json)
        if not isinstance(data, list) or not data:
            raise ValueError("criteria must be a non-empty list")
        return [EvaluationCriteria(**item) for item in data]
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid criteria JSON")


@router.post("/pre-evaluate", response_model=PreEvaluationResponse)
async def pre_evaluate(
    file: UploadFile = File(...),
    assignment_description: str = Form(...),
    criteria_json: str = Form(...),
    assignment_id: str | None = Form(None),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_auth),
):
    criteria = parse_criteria(criteria_json)

    try:
        content = await file.read()
        assignment = process_assignment_file(file.filename or "", content)
        return await run_pre_evaluation(
            assignment=assignment,
            assignment_description=assignment_description,
            criteria=criteria,
            assignment_id=assignment_id,
            access_token=credentials.credentials if credentials else None,
        )
    except FileProcessingError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except EvaluationConfigurationError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except EvaluationProviderError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except PreEvaluationAuthError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except PreEvaluationStorageError as e:
        raise HTTPException(status_code=503, detail=str(e))