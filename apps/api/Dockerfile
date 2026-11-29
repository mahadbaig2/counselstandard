FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-eng tesseract-ocr-urd \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY apps ./apps
COPY fixtures ./fixtures
COPY supabase/migrations ./supabase/migrations
EXPOSE 8000
CMD ["sh", "-c", "if [ \"$APPLY_NEON_MIGRATIONS\" = true ]; then python -m apps.api.db.migrate_neon || exit $?; fi; exec python -m uvicorn apps.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
