FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
ARG APP_COMMIT=""
ARG APP_BUILD_DATE=""
ENV APP_COMMIT=$APP_COMMIT APP_BUILD_DATE=$APP_BUILD_DATE
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
# لا ننشئ migrations تلقائياً عند التشغيل؛ تُدار migrations من ملفات المشروع.
CMD ["sh","-c","python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --threads 4 --timeout 120"]
