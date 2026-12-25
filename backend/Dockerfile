FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY backend/backend_requirements.txt /app/backend/backend_requirements.txt
RUN python -m pip install --no-cache-dir -r backend/backend_requirements.txt
COPY backend /app/backend
COPY ml /app/ml
COPY alembic /app/alembic
COPY alembic.ini /app/alembic.ini
# COPY preserves restrictive host permissions, including checkouts with umask 077.
RUN chmod -R a+rX /app/backend /app/ml /app/alembic /app/alembic.ini \
    && useradd --create-home --uid 10001 finsight \
    && mkdir -p /data/raw /data/reports \
    && chown -R finsight:finsight /data
USER finsight
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
