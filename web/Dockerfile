FROM python:3.13-slim

WORKDIR /app

COPY web/requirements-web.txt .

RUN pip install --no-cache-dir -r requirements-web.txt

COPY web/ web/
COPY data/ data/

EXPOSE 8050

CMD ["python", "web/app.py"]