# Minimal Dockerfile for Mori API (skeleton) with non-root user.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install build deps and runtime deps
COPY pyproject.toml /app/pyproject.toml
RUN pip install --no-cache-dir --upgrade pip

# Copy source before editable install
COPY mori_ai /app/mori_ai
COPY api /app/api
COPY configs /app/configs
COPY demos /app/demos
COPY tests /app/tests
COPY PRD.md /app/PRD.md

RUN pip install --no-cache-dir -e .[dev]

# Create non-root user
RUN adduser --disabled-password --gecos "" mori && chown -R mori:mori /app
USER mori

EXPOSE 8000

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
