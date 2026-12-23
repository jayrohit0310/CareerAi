FROM python:3.11-slim

WORKDIR /app/server
ENV PYTHONPATH=/app

# Install system dependencies (e.g. for PostgreSQL, spaCy, audio processing)
RUN apt-get update && apt-get install -y gcc libpq-dev && rm -rf /var/lib/apt/lists/*

COPY server/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY server/ ./
COPY ml/ /app/ml/

# Run uvicorn on Render's injected PORT (or 8080 locally)
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
