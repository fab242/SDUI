ARG BUILD_FROM
FROM $BUILD_FROM

RUN pip install --no-cache-dir requests==2.32.3

WORKDIR /app
COPY app /app/app
COPY bootstrap.py /app/bootstrap.py
# Match the observed HA container: no entrypoint, direct bootstrap command.
ENTRYPOINT []
CMD ["python", "/app/bootstrap.py"]
