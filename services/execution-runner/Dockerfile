FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends nodejs npm \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir pytest httpx \
    && useradd -u 1000 -m runner

WORKDIR /runner
COPY packages/shared/python /runner/packages/shared/python
COPY services/execution-runner/src /runner/services/execution-runner/src

ENV PYTHONPATH=/runner/packages/shared/python:/runner/services/execution-runner/src

USER runner
WORKDIR /work

ENTRYPOINT ["python", "-m", "softwaretestpilot_execution_runner"]