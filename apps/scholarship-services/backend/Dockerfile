# Build from repository root:
#   docker build -f apps/scholarship-services/backend/Dockerfile .
# Shared package strategy: build-context copy per backend (no private PyPI, no editable install).

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

RUN addgroup --system civicbridge && adduser --system --ingroup civicbridge civicbridge

COPY apps/scholarship-services/backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY shared /app/shared
COPY apps/scholarship-services/backend/app /app/app
COPY apps/scholarship-services/backend/alembic.ini /app/alembic.ini

RUN chown -R civicbridge:civicbridge /app
USER civicbridge

EXPOSE 8001

CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8001} --workers 1"]
