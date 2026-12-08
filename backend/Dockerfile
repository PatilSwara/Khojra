FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HUB_OFFLINE=1 \
    KHOJRA_ALLOW_LIVE_IMPORT=false \
    KHOJRA_ENABLE_SCHEDULER=false

WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && useradd --system --uid 10001 --create-home khojra \
    && mkdir -p /app/local_data/models \
    && chown -R khojra:khojra /app/local_data

COPY --chown=khojra:khojra alembic.ini .
COPY --chown=khojra:khojra backend/ backend/
COPY --chown=khojra:khojra data/ data/

USER khojra
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
