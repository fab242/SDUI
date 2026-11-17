FROM python:3.12-alpine

RUN apk add --no-cache tzdata \
    && pip install --no-cache-dir requests==2.32.3

WORKDIR /app
COPY app /app/app
COPY bootstrap.py /app/bootstrap.py

CMD ["python", "/app/bootstrap.py"]
