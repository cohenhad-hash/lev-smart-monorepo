from fastapi import APIRouter, HTTPException

from .explanations_service import (
    ExplanationConfigurationError,
    ExplanationProviderError,
    explain_feedback,
)
from .explanations_schemas import ExplanationRequest, ExplanationResponse

router = APIRouter(prefix="/api/ai", tags=["AI Explanation"])


@router.post("/explain", response_model=ExplanationResponse)
async def explain(request: ExplanationRequest):
    try:
        return await explain_feedback(request)
    except ExplanationConfigurationError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except ExplanationProviderError as e:
        raise HTTPException(status_code=502, detail=str(e))