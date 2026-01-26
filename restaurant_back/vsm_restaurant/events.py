from pydantic import BaseModel
from typing import Literal

class PaymentInitiated(BaseModel):
    order_id: int
    amount: float
    currency: str = "RUB"
    description: str

class PaymentCompleted(BaseModel):
    order_id: int
    transaction_id: str
    status: Literal["completed"] = "completed"