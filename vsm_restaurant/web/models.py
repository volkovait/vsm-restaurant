
from typing import List
from pydantic import BaseModel


class OrderItemCreate(BaseModel):
    menu_item_id: int
    quantity: int


class OrderCreate(BaseModel):
    seat_id: str
    payment_form: str  # will be converted to PaymentForm enum
    status: str = "pending_payment"  # will be converted to OrderStatus enum
    total: float
    transaction_id: str | None = None
    items: List[OrderItemCreate]