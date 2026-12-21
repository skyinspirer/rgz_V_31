# Мебель на заказ · вариант 31

[![CI/CD](https://github.com/skyinspirer/rgz_V_31/actions/workflows/pipeline.yml/badge.svg)](https://github.com/skyinspirer/rgz_V_31/actions/workflows/pipeline.yml)


## Запуск в PowerShell

В корне проекта при работающем Docker Desktop выполните команды. Пароль задайте при первом запуске и используйте тот же для существующего тома PostgreSQL.

```powershell
$env:POSTGRES_PASSWORD = Read-Host "Пароль PostgreSQL" -MaskInput
docker compose up -d --build
docker compose ps -a
Invoke-RestMethod http://localhost:8000/health
```

Команда -MaskInput требует PowerShell 7. В Windows PowerShell 5.1 вместо первой строки используйте `$env:POSTGRES_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Пароль' -AsSecureString)).Password`.

Схему создаёт migrate. После его завершения с кодом 0 откройте http://localhost:8000/docs. Передавайте X-Role и X-Actor (например, client и Ivan). Для создания заказа используйте POST /api/v1/orders.

```json
{"customer":"Иван","furniture_type":"Шкаф","material":"Дуб","address":"Садовая, 10","budget":80000}
```

В POST /api/v1/orders/{id}/actions/{action} подставьте UUID заказа и код действия. Последовательность для проверки:

| X-Role | Действие | Тело |
|---|---|---|
| client | submit | {} |
| designer | design | {"sketch":"Шкаф-купе","price":75000} |
| measurer | measure | {"measurements":"2000 × 600 × 2400 мм"} |
| client | approve | {} |
| production | start | {} |
| production | finish | {} |

[Состояния и переходы](docs/transitions.md) · [BPMN](docs/process.png) · [UML](docs/states.png)

## Проверки и остановка

Запустите после готовности app. Тесты работают внутри контейнера, порт БД открывать не нужно.

```powershell
docker compose run --rm --no-deps -v "${PWD}:/service:ro" app ruff check --no-cache .
docker compose run --rm --no-deps -v "${PWD}:/service:ro" app python -B -m pytest -p no:cacheprovider
docker compose down
```

## GitHub Actions

Добавьте секрет POSTGRES_PASSWORD. Обязательные проверки для main — lint, test, build. Для сравнения в отдельной временной ветке удалите обе строки `cache: pip`, добавьте `needs: lint` в test и `needs: test` в build. Не сливайте эту ветку. Сравните три прогона каждого варианта на pull request после создания кэша в main.


## Оптимизация конвейера

Стадии lint, test и build выполняются параллельно.
Для ускорения установки зависимостей используется кэширование pip.