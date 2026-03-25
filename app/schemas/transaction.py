from pydantic import BaseModel
from datetime import datetime

class TransactionResponse(BaseModel):
    id: int
    amount: float
    recipient: str
    timestamp: datetime
    is_fraud: int
    confidence: float

    class Config:
        from_attributes = True