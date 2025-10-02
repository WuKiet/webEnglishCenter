FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    celery==5.5.3 \
    django==5.2.7 \
    django-environ==0.12.0 \
    djangorestframework==3.16.1 \
    django-allauth==65.11.2 \
    django-axes==8.0.0 \
    django-filter==25.1 \
    django-import-export==4.3.10 \
    django-constance==4.3.2 \
    django-simple-history==3.10.1 \
    django-auditlog==3.2.1 \
    pandas==2.3.3 \
    xlwt==1.3.0 \
    redis==6.4.0 \
    gunicorn==23.0.0 \
    psycopg2-binary==2.9.10

COPY . /app
