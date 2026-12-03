FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df

ARG CRM_API_REVISION
LABEL org.opencontainers.image.revision=${CRM_API_REVISION}
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.lock /app/requirements.lock
RUN python -c 'import os,re; assert re.fullmatch(r"[0-9a-f]{40}", os.environ["CRM_API_REVISION"])' \
    && pip install --no-cache-dir --require-hashes --no-deps -r /app/requirements.lock \
    && python -m compileall -q --force --invalidation-mode checked-hash /usr/local/lib/python3.12/site-packages

COPY app /app/app

EXPOSE 8080
CMD ["python", "-m", "uvicorn", "app.main:app", "--host=0.0.0.0", "--port=8080"]