FROM python:3.13-slim
WORKDIR /app
COPY minmincorp ./minmincorp
ENV MMC_STATE_DIR=/data PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 8787
RUN useradd -m mmc && mkdir -p /data && chown mmc /data
USER mmc
HEALTHCHECK --interval=60s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8787/')" || exit 1
CMD ["sh", "-c", "python -m minmincorp --state /data init >/dev/null 2>&1 || true; exec python -m minmincorp --state /data serve --host 0.0.0.0"]
