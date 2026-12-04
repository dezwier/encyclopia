FROM python:3.12-slim

WORKDIR /app
# Fewer glibc malloc arenas: the threadpool otherwise keeps freed memory per thread.
ENV MALLOC_ARENA_MAX=2
COPY pyproject.toml .
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini .
COPY scripts ./scripts
RUN pip install --no-cache-dir .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
