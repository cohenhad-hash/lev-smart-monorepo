from pydantic import BaseModel


class EmailVerificationResult(BaseModel):
    message: str
