FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APP_ENV=production \
    COMI_STORAGE_BACKEND=firestore

# Install system dependencies for HTTPS, health checks and CPU OCR.
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    libgomp1 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install python dependencies
COPY requirements.firebase.txt .
RUN pip install --no-cache-dir -r requirements.firebase.txt

# Copy application code
COPY backend/__init__.py ./backend/__init__.py
COPY backend/app ./backend/app
COPY frontend ./frontend

# Render provides the port in $PORT
EXPOSE 8000

CMD ["sh", "-c", "uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
