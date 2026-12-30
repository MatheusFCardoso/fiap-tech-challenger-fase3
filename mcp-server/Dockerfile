FROM python:3.13-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
WORKDIR /app
COPY requirements.txt requirements.lock ./
RUN pip install --disable-pip-version-check --no-cache-dir -r requirements.txt -c requirements.lock
COPY src/ src/
USER 65532:65532
CMD ["python", "-m", "clinical_mcp.server"]
