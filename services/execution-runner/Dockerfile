FROM mcr.microsoft.com/playwright:v1.49.1-noble

ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
ENV PYTHONPATH=/runner/packages/shared/python:/runner/services/execution-runner/src

WORKDIR /runner
COPY packages/shared/python /runner/packages/shared/python
COPY services/execution-runner/src /runner/services/execution-runner/src
COPY services/execution-runner/playwright.config.mjs /runner/playwright.config.mjs

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-pip \
    && npm install -g @playwright/test@1.49.1 \
    && pip3 install --no-cache-dir --break-system-packages pytest httpx "pydantic>=2.7,<3" \
    && ln -sf /usr/bin/python3 /usr/bin/python \
    && chmod -R a+rX /ms-playwright \
    && chown -R 1000:1000 /runner \
    && rm -rf /var/lib/apt/lists/*

USER 1000
WORKDIR /work

ENTRYPOINT ["python3", "-m", "softwaretestpilot_execution_runner"]