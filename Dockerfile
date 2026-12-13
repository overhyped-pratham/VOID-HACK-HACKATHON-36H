# Stage 1: build the React + Vite frontend
FROM node:22-alpine AS ui-builder
WORKDIR /app/ui
COPY ui/package.json ui/package-lock.json ./
RUN npm ci
COPY ui/ ./
RUN npm run build

# Stage 2: FastAPI + DuckDB forensic engine
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ABHEDYA_MEMORY_LIMIT=350MB

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY api/ ./api/
COPY engine/ ./engine/
COPY legal/ ./legal/
COPY auditor/ ./auditor/
COPY audits/ ./audits/
COPY --from=ui-builder /app/ui/dist ./ui/dist

RUN python engine/bootstrap.py

EXPOSE 8000
CMD ["sh", "-c", "python engine/bootstrap.py && exec uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
