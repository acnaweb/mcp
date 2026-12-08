FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src
WORKDIR /app
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ /app/src/
COPY scripts/ /app/scripts/
COPY tests/ /app/tests/
RUN mkdir -p /data && chown 10001:10001 /data
USER 10001
CMD ["python", "-m", "app.worker"]
