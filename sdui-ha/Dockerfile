FROM python:3.12-slim

RUN pip install --no-cache-dir requests==2.32.3

WORKDIR /srv
COPY app /srv/app

ENV SDUI_STATE_DIR=/data \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/srv
VOLUME ["/data"]

ENTRYPOINT ["python", "-m", "app.main"]
