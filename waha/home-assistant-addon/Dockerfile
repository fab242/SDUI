# HA läuft auf ARM64; WAHA stellt dafür das arm-Image bereit.
FROM devlikeapro/waha:arm

COPY run-waha.sh /run-waha.sh
COPY dashboard-proxy.js /dashboard-proxy.js
RUN chmod +x /run-waha.sh

ENTRYPOINT ["/run-waha.sh"]
