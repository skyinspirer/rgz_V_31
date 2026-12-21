# Раздел VII. Задания 1–2. Сборка окружения.
FROM python:3.12 AS builder
WORKDIR /build
COPY requirements.txt .
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# Раздел VII. Задания 3–5. Запуск приложения.
FROM python:3.12-slim AS runtime
WORKDIR /service
RUN useradd --create-home furniture
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY app/ app/
COPY scripts/ scripts/
# VII.3. Запускаем приложение без прав root.
USER furniture
# VII.5. Проверяем HTTP-ответ средствами Python.
HEALTHCHECK --interval=10s --timeout=5s --retries=5 CMD python -c "from urllib.request import urlopen; urlopen('http://localhost:8000/health', timeout=4)"
# VII.4. Uvicorn принимает запросы на порту 8000.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
