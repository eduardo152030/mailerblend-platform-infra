FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df

ARG SIGNALS_WORKER_REVISION
LABEL org.opencontainers.image.revision=${SIGNALS_WORKER_REVISION}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.lock /app/requirements.lock
RUN python -c 'import os,re; assert re.fullmatch(r"[0-9a-f]{40}", os.environ["SIGNALS_WORKER_REVISION"])' \
    && pip install --no-cache-dir --require-hashes --no-deps -r /app/requirements.lock \
    && python -m compileall -q --force --invalidation-mode checked-hash /usr/local/lib/python3.12/site-packages
COPY signals_worker.py /app/signals_worker.py
USER 65532:65532
EXPOSE 3001
CMD ["python", "-u", "/app/signals_worker.py"]
