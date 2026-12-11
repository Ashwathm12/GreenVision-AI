FROM node:20-alpine AS frontend-build
WORKDIR /workspace/frontend
COPY frontend/package.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MODELS_DIR=/app/models \
    MODEL_CONFIG_PATH=/app/models/config.yaml \
    LUMIPEST_AUTH_DB=/data/lumipest_users.sqlite3 \
    FRONTEND_DIST_DIR=/app/frontend/dist
WORKDIR /app
RUN mkdir -p /data
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY models ./models
COPY --from=frontend-build /workspace/frontend/dist ./frontend/dist
EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
