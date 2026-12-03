# Reproducible local synthetic provider/result exporter image.
ARG PYTHON_IMAGE
FROM ${PYTHON_IMAGE:?immutable Python image digest required}
ARG SOURCE_REVISION
ARG PYTHON_IMAGE
LABEL org.opencontainers.image.revision=${SOURCE_REVISION}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY mock_provider.py e2e_smoke.py ./
RUN python3 -c 'import os,re; assert re.fullmatch(r"[0-9a-f]{40}", os.environ["SOURCE_REVISION"]); assert re.fullmatch(r".+@sha256:[0-9a-f]{64}", os.environ["PYTHON_IMAGE"])' \
    && python3 -c 'from pathlib import Path; [compile(p.read_bytes(), str(p), "exec") for p in (Path("mock_provider.py"), Path("e2e_smoke.py"))]'
USER 65532:65532
EXPOSE 8080
CMD ["python3", "/app/mock_provider.py", "--mode", "mock"]
