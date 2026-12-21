# Раздел II. Задания 1–5. Модель состояний заказа мебели (вариант 31).
# Раздел IV. Задания 1–3, 5. Паттерн «Состояние» и проверка прав.
from typing import ClassVar

from fastapi import HTTPException

from app.models import Order
from app.schemas import ActionData


# IV.1. Для каждого действия указываем роль и целевой статус.
class State:
    actions: ClassVar[dict[str, tuple[str, str | None]]] = {}

    def execute(self, order: Order, action: str, role: str, data: ActionData):
        # IV.5. Проверяем допустимость действия, затем полномочия роли.
        if action not in self.actions:
            raise HTTPException(409, "Действие недоступно в текущем состоянии")
        required_role, target = self.actions[action]
        if role != required_role:
            raise HTTPException(403, "Роль не имеет права выполнять это действие")

        fields = data.model_fields_set - {"comment"}
        allowed = {
            "submit": {"budget", "material"},
            "measure": {"measurements"},
            "design": {"sketch", "price"},
        }.get(action, set())
        if not fields <= allowed or any(getattr(data, f) is None for f in fields):
            raise HTTPException(422, "Недопустимые поля действия")

        self.apply(order, action, data)
        if target:
            order.status = target

    def apply(self, order: Order, action: str, data: ActionData):
        # Для простых переходов достаточно сменить статус.
        pass


class Draft(State):
    # Черновик. Клиент может уточнить материал и бюджет перед отправкой.
    actions: ClassVar[dict[str, tuple[str, str | None]]] = {
        "submit": ("client", "preparing"),
        "cancel": ("client", "cancelled"),
    }

    def apply(self, order, action, data):
        if action == "submit":
            order.budget = data.budget or order.budget
            order.material = data.material or order.material


# II.5. Замер и эскиз могут поступить в любом порядке.
class Preparing(State):
    # Подготовка. Замерщик и дизайнер работают в любом порядке.
    actions: ClassVar[dict[str, tuple[str, str | None]]] = {
        "measure": ("measurer", None),
        "design": ("designer", None),
        "cancel": ("client", "cancelled"),
    }

    def apply(self, order, action, data):
        if action == "measure":
            if order.measurements:
                raise HTTPException(409, "Размеры уже внесены")
            if not data.measurements:
                raise HTTPException(422, "Укажите результаты замера")
            order.measurements = data.measurements
        elif action == "design":
            if order.sketch:
                raise HTTPException(409, "Эскиз уже подготовлен")
            if not data.sketch or not data.price:
                raise HTTPException(422, "Укажите эскиз и стоимость в рублях")
            order.sketch = data.sketch
            order.price = data.price

        # II.5. Согласование начинается после получения обоих результатов.
        if order.measurements and order.sketch:
            order.status = "awaiting_approval"


# II.3. Сравнение цены с бюджетом и возврат на доработку.
class AwaitingApproval(State):
    # Согласование. Клиент рассматривает эскиз и стоимость.
    actions: ClassVar[dict[str, tuple[str, str | None]]] = {
        "approve": ("client", "approved"),
        "revise": ("client", "draft"),
        "reject": ("client", "rejected"),
        "return_over_budget": ("system", "draft"),
        # Истечение 7 дней без ответа моделируется действием системы.
        "expire": ("system", "expired"),
    }

    def apply(self, order, action, data):
        if action == "approve" and order.price > order.budget:
            raise HTTPException(422, "Стоимость превышает бюджет клиента")
        if action == "return_over_budget" and order.price <= order.budget:
            raise HTTPException(422, "Стоимость не превышает бюджет")
        if action in {"revise", "return_over_budget"}:
            order.measurements = None
            order.sketch = None
            order.price = None


class Approved(State):
    # Заказ согласован и ожидает начала изготовления.
    actions: ClassVar[dict[str, tuple[str, str | None]]] = {
        "start": ("production", "in_production"),
        "cancel": ("client", "cancelled"),
    }


class InProduction(State):
    # Производство изготавливает мебель по согласованному эскизу.
    actions: ClassVar[dict[str, tuple[str, str | None]]] = {
        "finish": ("production", "completed")
    }


class Completed(State):
    # Производство завершило изготовление мебели.
    actions: ClassVar[dict[str, tuple[str, str | None]]] = {}


class Rejected(State):
    # Клиент отклонил предложенный проект.
    actions: ClassVar[dict[str, tuple[str, str | None]]] = {}


class Cancelled(State):
    # Клиент отменил заказ до начала изготовления.
    actions: ClassVar[dict[str, tuple[str, str | None]]] = {}


class Expired(State):
    # Срок согласования истёк без ответа клиента.
    actions: ClassVar[dict[str, tuple[str, str | None]]] = {}


# IV.1. По коду статуса выбираем класс для очередного запроса.
STATES = {
    "draft": Draft,
    "preparing": Preparing,
    "awaiting_approval": AwaitingApproval,
    "approved": Approved,
    "in_production": InProduction,
    "completed": Completed,
    "rejected": Rejected,
    "cancelled": Cancelled,
    "expired": Expired,
}
