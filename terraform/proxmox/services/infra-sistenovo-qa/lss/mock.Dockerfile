# Reproducible local synthetic provider/result exporter image.
ARG PYTHON_IMAGE
FROM ${PYTHON_IMAGE:?immutable Python image digest required}
ARG SOURCE_REVISION
LABEL org.opencontainers.image.revision=${SOURCE_REVISION}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY mock_provider.py e2e_smoke.py ./
RUN test -n "${SOURCE_REVISION}" && python3 -m py_compile mock_provider.py e2e_smoke.py
USER 65532:65532
EXPOSE 8080
CMD ["python3", "/app/mock_provider.py", "--mode", "mock"]
