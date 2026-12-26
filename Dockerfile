FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements-server.txt .
RUN pip install --no-cache-dir -r requirements-server.txt

COPY pfin ./pfin
COPY pfin_server ./pfin_server
COPY migrations ./migrations
COPY alembic.ini .
COPY web ./web

USER 10001:10001
EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && exec uvicorn pfin_server.main:app --host 0.0.0.0 --port 8000"]
