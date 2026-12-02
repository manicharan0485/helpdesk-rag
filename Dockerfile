FROM python:3.12-slim

WORKDIR /srv
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

# Install dependencies first so this layer is cached when only code changes.
COPY pyproject.toml ./
RUN mkdir app && pip install .

COPY app ./app
COPY data ./data
COPY docs/runbooks ./docs/runbooks

# Run as an unprivileged user; the tool-call audit log goes to /srv/logs.
RUN useradd --create-home appuser && mkdir logs && chown appuser logs
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
