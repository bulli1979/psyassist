FROM python:3.13-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    CONFIG_PATH=/config/api.yaml \
    DATA_ROOT=/data \
    GI_PS_ROOT=/app/vendor/gi_ps

# Liberation-Fonts als Arial-Ersatz für gi_ps-PDFs (kein Windows-Mount nötig)
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-liberation \
    && mkdir -p /fonts \
    && ln -sf /usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf /fonts/arial.ttf \
    && ln -sf /usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf /fonts/arialbd.ttf \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY questionnaires ./questionnaires
COPY survey_catalog.json ./survey_catalog.json
COPY vendor ./vendor

EXPOSE 8080
CMD ["uvicorn", "prom_api.main:app", "--host", "0.0.0.0", "--port", "8080"]