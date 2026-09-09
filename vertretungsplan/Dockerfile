FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    TZ=Europe/Berlin \
    DATA_DIR=/data

RUN apt-get update && apt-get install -y --no-install-recommends \
        tzdata ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY vertretungsplan.py .

VOLUME ["/data"]
EXPOSE 8199
CMD ["python", "/app/vertretungsplan.py"]
