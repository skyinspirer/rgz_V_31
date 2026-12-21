# Раздел V. Задания 1–2. API заказов мебели.
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.database import get_db
from app.models import History, Order
from app.schemas import (
    ActionData,
    Error,
    Health,
    HistoryOut,
    OrderCreate,
    OrderList,
    OrderOut,
)
from app.states import STATES

app = FastAPI(title="Мебель на заказ", responses={422: {"model": Error}})
ORDERS = "/api/v1/orders"
DB = Annotated[Session, Depends(get_db)]

# Раздел IV. Задание 2. Роль и исполнитель передаются в заголовках.
Role = Annotated[str, Header(alias="X-Role", pattern=r"^[a-z_]+$")]
Actor = Annotated[str, Header(alias="X-Actor", pattern=r"\S")]


# Раздел IV. Задания 5–6. Единый формат ошибок.
def error(status, detail):
    codes = {
        403: "forbidden",
        404: "not_found",
        409: "invalid_action",
        422: "invalid_data",
        503: "db_unavailable",
    }
    body = Error(error=codes.get(status, "http_error"), detail=detail)
    return JSONResponse(status_code=status, content=body.model_dump())


@app.exception_handler(StarletteHTTPException)
async def http_error(request, exc):
    return error(exc.status_code, exc.detail)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    first = exc.errors()[0]
    field = ".".join(map(str, first["loc"]))
    return error(422, f"{field}: {first['msg']}")


@app.exception_handler(SQLAlchemyError)
async def database_error(request, exc):
    return error(503, "Не удалось выполнить запрос к базе данных")


# IV.4. При изменении блокируем строку до завершения транзакции.
def find_order(db, order_id, lock=False):
    order = db.get(Order, order_id, with_for_update=lock)
    if order is None:
        raise HTTPException(404, "Заказ не найден")
    return order


# V.1. Создаём черновик и первое событие в одной транзакции.
@app.post(ORDERS, status_code=201)
def create_order(data: OrderCreate, db: DB, role: Role, actor: Actor) -> OrderOut:
    if role != "client":
        raise HTTPException(403, "Создать заказ может только клиент")
    with db.begin():
        order = Order(**data.model_dump())
        db.add(order)
        db.flush()
        db.add(
            History(
                order_id=order.id,
                action="create",
                from_status=None,
                to_status=order.status,
                actor_role=role,
                actor=actor,
            )
        )
        result = OrderOut.model_validate(order)
    return result


# V.1. Получение заказа по UUID.
@app.get(ORDERS + "/{order_id}")
def get_order(order_id: UUID, db: DB) -> OrderOut:
    return OrderOut.model_validate(find_order(db, order_id))


# V.1. Отбор и постраничная выдача заказов.
@app.get(ORDERS)
def list_orders(
    db: DB,
    status: Annotated[list[str] | None, Query()] = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    material: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> OrderList:
    if created_from and created_to:
        start = (
            created_from
            if created_from.tzinfo
            else created_from.replace(tzinfo=UTC)
        )
        end = (
            created_to if created_to.tzinfo else created_to.replace(tzinfo=UTC)
        )
        if start > end:
            raise HTTPException(422, "Начало периода позже окончания")
    filters = []
    if status:
        if set(status) - STATES.keys():
            raise HTTPException(422, "Неизвестный статус заказа")
        filters.append(Order.status.in_(status))
    if created_from:
        filters.append(Order.created_at >= created_from)
    if created_to:
        filters.append(Order.created_at <= created_to)
    if material:
        filters.append(Order.material == material)
    # V.1. Считаем все совпадения до применения limit и offset.
    total = db.scalar(select(func.count()).select_from(Order).where(*filters))
    query = (
        select(Order)
        .where(*filters)
        .order_by(Order.created_at.desc(), Order.id)
        .limit(limit)
        .offset(offset)
    )
    return OrderList(items=db.scalars(query).all(), total=total)


# V.1. Учитываем роль и статус без проверки условий перехода.
@app.get(ORDERS + "/{order_id}/actions")
def available_actions(order_id: UUID, db: DB, role: Role) -> list[str]:
    order = find_order(db, order_id)
    state = STATES[order.status]()
    return [action for action, (owner, _) in state.actions.items() if owner == role]


# Раздел IV. Задание 4. Одна транзакция на действие и запись истории.
@app.post(ORDERS + "/{order_id}/actions/{action}")
def execute(
    order_id: UUID, action: str, data: ActionData, db: DB, role: Role, actor: Actor
) -> OrderOut:
    with db.begin():
        order = find_order(db, order_id, lock=True)
        previous = order.status
        STATES[previous]().execute(order, action, role, data)
        db.add(
            History(
                order_id=order.id,
                action=action,
                from_status=previous,
                to_status=order.status,
                actor_role=role,
                actor=actor,
                comment=data.comment,
            )
        )
        db.flush()
        result = OrderOut.model_validate(order)
    return result


# V.1. Выводим историю в порядке добавления событий.
@app.get(ORDERS + "/{order_id}/history")
def history(order_id: UUID, db: DB) -> list[HistoryOut]:
    find_order(db, order_id)
    query = select(History).where(History.order_id == order_id).order_by(History.id)
    return [HistoryOut.model_validate(event) for event in db.scalars(query)]


# V.1. Проверяем доступность базы реальным SQL-запросом.
@app.get("/health")
def health(db: DB) -> Health:
    db.execute(text("SELECT 1"))
    return Health(status="ok", db="ok")
