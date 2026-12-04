FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    LANG=C.UTF-8 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY scraping/requirements.txt ./scraping/requirements.txt
RUN pip install --no-cache-dir -r scraping/requirements.txt

COPY scraping/ ./scraping/

ENTRYPOINT ["python"]
