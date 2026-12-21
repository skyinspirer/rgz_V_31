# Раздел VI. Задание 1. Проверка API заказов мебели.
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app

URL = "/api/v1/orders"
ORDER = {
    "customer": "Иван",
    "furniture_type": "Шкаф",
    "material": "Дуб",
    "address": "Новосибирск, ул. Садовая, 10",
    "budget": 80000,
}


def headers(role):
    return {"X-Role": role, "X-Actor": "Test"}


@pytest.fixture
def client():
    # Изменения каждого теста откатываются целиком.
    with engine.connect() as connection:
        transaction = connection.begin()

        def test_db():
            with Session(connection, join_transaction_mode="create_savepoint") as db:
                yield db

        app.dependency_overrides[get_db] = test_db
        try:
            with TestClient(app) as api:
                yield api
        finally:
            app.dependency_overrides.clear()
            transaction.rollback()


@pytest.fixture
def order(client):
    response = client.post(URL, json=ORDER, headers=headers("client"))
    assert response.status_code == 201
    return URL + "/" + response.json()["id"]


def act(client, order, action, role="client", **fields):
    return client.post(f"{order}/actions/{action}", headers=headers(role), json=fields)


# VI.1. Проверяем ответ приложения при доступной базе.
def test_health(client):
    response = client.get("/health")
    assert response.status_code == 500
    assert response.json() == {"status": "ok", "db": "ok"}


# VI.1. Черновик должен иметь ровно одно событие создания.
def test_create(client, order):
    assert client.get(order).json()["status"] == "draft"
    events = client.get(order + "/history").json()
    assert len(events) == 1
    assert events[0]["action"] == "create"
    assert events[0]["from_status"] is None


# VI.1. Запрещённое действие не должно менять историю.
def test_invalid_action(client, order):
    response = act(client, order, "approve")
    assert response.status_code == 409
    assert response.json()["error"] == "invalid_action"
    assert len(client.get(order + "/history").json()) == 1


def test_wrong_role(client, order):
    assert act(client, order, "submit", "designer").status_code == 403


def test_errors(client):
    assert client.get(f"{URL}/{uuid4()}").status_code == 404
    response = client.post(URL, json={**ORDER, "budget": 0}, headers=headers("client"))
    assert response.status_code == 422
    assert set(response.json()) == {"error", "detail"}


# VI.1. Проверяем оба порядка выполнения параллельных задач.
@pytest.mark.parametrize("design_first", [True, False])
def test_production(client, order, design_first):
    assert act(client, order, "submit").json()["status"] == "preparing"
    steps = [
        ("design", "designer", {"sketch": "Шкаф-купе", "price": 80000}),
        ("measure", "measurer", {"measurements": "2000 × 600 × 2400 мм"}),
    ]
    if not design_first:
        steps.reverse()
    for (action, role, data), expected in zip(
        steps, ["preparing", "awaiting_approval"]
    ):
        assert act(client, order, action, role, **data).json()["status"] == expected
    assert act(client, order, "approve").json()["status"] == "approved"
    assert act(client, order, "start", "production").json()["status"] == "in_production"
    assert act(client, order, "finish", "production").json()["status"] == "completed"
    assert act(client, order, "cancel").status_code == 409


# VI.1. Проверяем отказ в согласовании и повторную отправку.
def test_over_budget(client, order):
    act(client, order, "submit")
    act(client, order, "design", "designer", sketch="Шкаф", price=90000)
    act(client, order, "measure", "measurer", measurements="2000 × 600 × 2400 мм")
    actions = client.get(order + "/actions", headers=headers("client")).json()
    assert "approve" in actions
    assert act(client, order, "approve").status_code == 422
    result = act(client, order, "return_over_budget", "system").json()
    assert result["status"] == "draft"
    assert result["measurements"] is None and result["sketch"] is None
    assert act(client, order, "submit", budget=90000).json()["status"] == "preparing"


# VI.1. Проверяем фильтрацию и ограничение размера страницы.
def test_list(client, order):
    response = client.get(URL + "?status=draft&status=approved&material=Дуб&limit=1")
    assert response.status_code == 200
    assert response.json()["total"] >= 1
    assert len(response.json()["items"]) == 1
    assert client.get(URL + "?limit=101").status_code == 422


@pytest.mark.parametrize(
    "action,role,target",
    [
        ("reject", "client", "rejected"),
        ("expire", "system", "expired"),
        ("revise", "client", "draft"),
    ],
)
def test_decision(client, order, action, role, target):
    act(client, order, "submit")
    act(client, order, "measure", "measurer", measurements="2100 × 600 мм")
    act(client, order, "design", "designer", sketch="Шкаф", price=75000)
    assert act(client, order, "return_over_budget", "system").status_code == 422
    assert (
        act(client, order, action, role, comment="Проверка").json()["status"] == target
    )
    events = client.get(order + "/history").json()
    assert [event["action"] for event in events] == [
        "create",
        "submit",
        "measure",
        "design",
        action,
    ]
    assert events[-1]["comment"] == "Проверка"
    if target == "draft":
        assert act(client, order, "submit").json()["status"] == "preparing"
    else:
        assert act(client, order, "submit").status_code == 409


@pytest.mark.parametrize("stage", ["draft", "preparing", "approved"])
def test_cancel(client, order, stage):
    if stage != "draft":
        act(client, order, "submit")
    if stage == "approved":
        act(client, order, "design", "designer", sketch="Эскиз", price=80000)
        act(client, order, "measure", "measurer", measurements="2000 мм")
        act(client, order, "approve")
    assert act(client, order, "cancel").json()["status"] == "cancelled"
    assert act(client, order, "submit").status_code == 409


# VI.1. Дата начала не должна быть позже даты окончания.
def test_invalid_period(client):
    response = client.get(URL + "?created_from=2026-03-02&created_to=2026-03-01")
    assert response.status_code == 422
