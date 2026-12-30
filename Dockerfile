# Builds the frontend's static export, then a slim runtime image that
# serves both the API and those static files from one FastAPI process
# (see backend/app/main.py's StaticFiles mount) - this is the single
# image Azure Container Apps runs (build brief section 11).

FROM node:22-alpine AS frontend-build
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
WORKDIR /app

COPY requirements.lock.txt .
RUN pip install --no-cache-dir -r requirements.lock.txt

COPY backend/ ./backend/
COPY --from=frontend-build /src/frontend/out ./frontend/out
# Only the saved run files - not the harness/questions, which are dev-only
# and never run against production (build brief section 12).
COPY eval/results/ ./eval/results/

EXPOSE 8000
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
