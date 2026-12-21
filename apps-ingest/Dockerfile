FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY ingest.example.yaml /config/ingest.yaml

ENV INGEST_CONFIG=/config/ingest.yaml
CMD ["python", "src/ingest.py"]
