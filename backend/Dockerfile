FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/backend /app
RUN mkdir -p /app/data /app/data/cache /app/staticfiles \
    && addgroup --system teamflow \
    && adduser --system --ingroup teamflow teamflow \
    && chown -R teamflow:teamflow /app

USER teamflow

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health/', timeout=3)" || exit 1

CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py collectstatic --noinput && if [ \"${TEAMFLOW_SEED_DEMO:-False}\" = \"True\" ] && [ ! -f /app/data/.demo-seeded ]; then python manage.py seed_demo && touch /app/data/.demo-seeded; fi && exec gunicorn backend.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 60 --access-logfile - --error-logfile -"]
