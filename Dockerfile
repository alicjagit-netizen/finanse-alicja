FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
WORKDIR /srv/app
CMD exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}
