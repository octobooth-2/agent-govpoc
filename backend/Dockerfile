FROM python:3.15-alpine
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN apk upgrade --no-cache && pip install --no-cache-dir uv && uv sync --frozen --no-dev --no-install-project
COPY app ./app
RUN adduser -D app && mkdir /data && chown app:app /data
USER app
ENV DATABASE_URL=sqlite:////data/agentgov.db
EXPOSE 8000
CMD [".venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
