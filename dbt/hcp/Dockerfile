FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    LANG=C.UTF-8 \
    PYTHONDONTWRITEBYTECODE=1 \
    DBT_PROFILES_DIR=/app

WORKDIR /app
COPY dbt/hcp/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY dbt/hcp/ ./
RUN mv profiles_docker.yml profiles.yml
ENTRYPOINT ["dbt"]