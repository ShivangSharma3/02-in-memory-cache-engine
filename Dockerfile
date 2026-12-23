FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY cache_engine/ ./cache_engine/
COPY frontend/ ./frontend/
COPY core/ ./core/
RUN useradd --create-home cacheuser
USER cacheuser
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "core.main:app", "--host", "0.0.0.0", "--workers", "1"]
