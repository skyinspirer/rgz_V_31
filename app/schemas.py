# Раздел V. Задание 2. Схемы запросов и ответов.
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Rubles = Annotated[int, Field(gt=0, le=2_147_483_647, strict=True)]


# V.2. Обязательные поля нового заказа.
class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer: Text
    furniture_type: Text
    material: Text
    address: Text
    budget: Rubles


# V.2. Действие может менять только разрешённые для него поля.
class ActionData(BaseModel):
    model_config = ConfigDict(extra="forbid")
    comment: Text | None = None
    measurements: Text | None = None
    sketch: Text | None = None
    price: Rubles | None = None
    budget: Rubles | None = None
    material: Text | None = None


# V.2. Данные заказа после сохранения в БД.
class OrderOut(OrderCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    number: str
    status: str
    created_at: datetime
    updated_at: datetime
    measurements: str | None
    sketch: str | None
    price: int | None


class OrderList(BaseModel):
    items: list[OrderOut]
    total: int


# V.2. Для создания заказа исходный статус пуст.
class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_id: UUID
    action: str
    from_status: str | None
    to_status: str
    actor_role: str
    actor: str
    comment: str | None
    occurred_at: datetime


class Health(BaseModel):
    status: str
    db: str


class Error(BaseModel):
    error: str
    detail: str
