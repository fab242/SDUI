ARG BUILD_ARCH
FROM ghcr.io/home-assistant/aarch64-base-python@sha256:390ad6891c038f1a5cd998752ceac8c720f95825629194e99c3aa25b514efb33 AS base-aarch64
FROM ghcr.io/home-assistant/amd64-base-python@sha256:3018a2da8710f293bb6e60ab0288e92110c5b9ccf84c1888a43cd1fb0de7c53b AS base-amd64
FROM base-${BUILD_ARCH}

RUN apk add --no-cache tzdata \
    && pip install --no-cache-dir requests==2.32.3

WORKDIR /app
COPY app /app/app
COPY bootstrap.py /app/bootstrap.py

CMD ["python", "/app/bootstrap.py"]
