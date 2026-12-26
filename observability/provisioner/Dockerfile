# Zero-dependency OpenObserve dashboards, alerts, and retention provisioner image.
# Built from Integrena/infra repository root: docker build -f observability/provisioner/Dockerfile .
FROM python:3.13-slim

WORKDIR /app
COPY observability /app/observability

RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin integrena \
    && chown -R 10001:10001 /app

USER 10001:10001
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

ENTRYPOINT ["python3", "-m", "observability.provisioner.provision_all"]
