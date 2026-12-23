from __future__ import annotations

from urllib.parse import urlparse, urlunparse


def docker_reachable_target_url(target_base_url: str) -> str:
    """Rewrite loopback URLs so containers can reach a host-published target."""
    parsed = urlparse(target_base_url.rstrip("/"))
    if parsed.hostname not in {"127.0.0.1", "localhost"}:
        return target_base_url.rstrip("/")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    netloc = f"host.docker.internal:{port}"
    return urlunparse((parsed.scheme, netloc, parsed.path, "", "", "")).rstrip("/")


# No package.json in the read-only bundle; avoid importing @playwright/test from /work.
PLAYWRIGHT_CONFIG_FILENAME = "playwright.config.mjs"
PLAYWRIGHT_CONFIG_MJS = """export default {
  use: {
    baseURL: process.env.BASE_URL || process.env.STP_TARGET_BASE_URL,
    trace: 'on',
    screenshot: 'only-on-failure',
    headless: true,
  },
  outputDir: '/output/test-results',
  reporter: [
    ['junit', { outputFile: '/output/playwright-junit.xml' }],
    ['line'],
  ],
};
"""

# Back-compat alias for imports expecting PLAYWRIGHT_CONFIG_TS.
PLAYWRIGHT_CONFIG_TS = PLAYWRIGHT_CONFIG_MJS