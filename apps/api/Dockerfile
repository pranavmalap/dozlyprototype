# Build context is the repo root (see docker-compose.yml): the API imports the
# orchestrator package and reads course content from content/.
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY apps/api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY services/orchestrator /opt/orchestrator
RUN pip install --no-cache-dir "/opt/orchestrator[postgres,sqlite]"

COPY content ./content
COPY apps/api/app ./app
ENV CONTENT_DIR=/app/content

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
