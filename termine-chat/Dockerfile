ARG BUILD_FROM
FROM $BUILD_FROM

RUN pip install --no-cache-dir requests==2.32.3

WORKDIR /app
COPY app.py bootstrap.py /app/
COPY rootfs /

RUN chmod a+x /etc/services.d/termine-chat/run
