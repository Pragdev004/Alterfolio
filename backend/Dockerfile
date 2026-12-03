# Alterfolio V2 backend. Pinned install from constraints.txt; applies migrations, then serves on 8000.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml constraints.txt ./
COPY app ./app
RUN python -m pip install --no-cache-dir -c constraints.txt .
COPY alembic.ini ./
COPY migrations ./migrations
COPY config ./config
RUN useradd --system --no-create-home alterfolio
USER alterfolio
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.api.main:create_app --factory --host 0.0.0.0 --port 8000"]
