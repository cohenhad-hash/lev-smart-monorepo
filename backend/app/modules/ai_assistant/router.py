import json

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from .schemas import (
    ChatRequest,
    ChatResponse,
    EvaluationCriteria,
    EvaluationResponse,
)
from .service import generate_response
from .file_processor import process_assignment_file, FileProcessingError
from .evaluation_service import (
    evaluate_assignment,
    EvaluationConfigurationError,
    EvaluationProviderError,
)

router = APIRouter(prefix="/api/ai", tags=["AI Assistant"])


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    try:
        reply = await generate_response(request.message)
        return ChatResponse(reply=reply)
    except ValueError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception:
        raise HTTPException(status_code=502, detail="AI service request failed")


@router.post("/evaluate", response_model=EvaluationResponse)
async def evaluate(
    file: UploadFile = File(...),
    assignment_description: str = Form(...),
    criteria_json: str = Form(...),
    submission_id: str | None = Form(None),
):
    try:
        content = await file.read()
        assignment = process_assignment_file(file.filename or "", content)

        criteria_data = json.loads(criteria_json)
        criteria = [EvaluationCriteria(**item) for item in criteria_data]

        return await evaluate_assignment(
            assignment=assignment,
            assignment_description=assignment_description,
            criteria=criteria,
            submission_id=submission_id,
        )

    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid criteria JSON")
    except FileProcessingError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except EvaluationConfigurationError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except EvaluationProviderError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        raise HTTPException(status_code=502, detail="AI evaluation failed")