FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=8003

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend/app /app/backend/app
COPY backend/data /app/data
COPY backend/data /app/backend/data
COPY procurement-world-simulator.html /app/procurement-world-simulator.html

WORKDIR /app/backend
EXPOSE 8003
CMD sh -c "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8003}"
