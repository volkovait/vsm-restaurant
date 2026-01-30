# vsm_restaurant/db/models.py
from datetime import datetime
from enum import Enum
from typing import Optional, List

from pydantic import ConfigDict
from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import Column, Enum as SAEnum, JSON
from sqlalchemy.dialects.postgresql import JSONB


# === Enums ===
class PaymentForm(str, Enum):
    ONLINE = "online"
    TERMINAL = "terminal"
    CASH = "cash"


class OrderStatus(str, Enum):
    PENDING_PAYMENT = "pending_payment"
    PAID = "paid"
    COOKING = "cooking"
    PARTIALLY_DELIVERED = "partially_delivered"
    COMPLETED = "completed"


class TaskStatus(str, Enum):
    QUEUED = "queued"
    COOKING = "cooking"
    READY = "ready"
    DELIVERING = "delivering"
    DELIVERED = "delivered"


# === Models ===
class Ingredient(SQLModel, table=True):
    __tablename__ = "ingredients"
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(max_length=100, index=True, unique=True)
    stock: float = Field(default=0.0, ge=0)


class MenuItem(SQLModel, table=True):
    __tablename__ = "menu_items"
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(max_length=100, index=True)
    price: float = Field(gt=0)
    # Состав: [{"ingredient_id": 1, "quantity": 0.5}, ...]
    composition: List[dict] = Field(
        default_factory=list,
        sa_column=Column(JSONB)  # ← PostgreSQL JSONB
    )


class Order(SQLModel, table=True):
    __tablename__ = "orders"
    id: Optional[int] = Field(default=None, primary_key=True)
    seat_id: str = Field(max_length=10, index=True)  # "5B", "12A"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    payment_form: PaymentForm = Field(sa_column=Column(SAEnum(PaymentForm)))
    status: OrderStatus = Field(
        default=OrderStatus.PENDING_PAYMENT,
        sa_column=Column(SAEnum(OrderStatus))
    )
    total: float = Field(ge=0)
    transaction_id: Optional[str] = Field(max_length=100, default=None)

    items: List[dict] = Field(
        default_factory=list,
        sa_column=Column(JSONB) 
    )
    # Связь с задачами
    tasks: List["CookingTask"] = Relationship(back_populates="order")


class CookingTask(SQLModel, table=True):
    __tablename__ = "cooking_tasks"
    id: Optional[int] = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key="orders.id", index=True)
    menu_item_id: int = Field(foreign_key="menu_items.id", index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    status: TaskStatus = Field(
        default=TaskStatus.QUEUED,
        sa_column=Column(SAEnum(TaskStatus))
    )

    # Связи
    order: Order = Relationship(back_populates="tasks")
    menu_items: MenuItem = Relationship()