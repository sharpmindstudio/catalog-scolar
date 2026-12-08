FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libjpeg-dev zlib1g-dev ca-certificates curl gnupg unzip xz-utils fontconfig procps \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
RUN python -m playwright install chromium
RUN python -m playwright install-deps chromium && rm -rf /var/lib/apt/lists/*

COPY . .

RUN mkdir -p /app/static /app/data /app/media /app/staticfiles
RUN python manage.py collectstatic --noinput

EXPOSE 8000

ENV CSRF_TRUSTED_ORIGINS="https://*.duckdns.org,http://localhost:8069"

CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py init_an_scolar && (python manage.py run_adservio_scheduler &) && exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --timeout 120"]
