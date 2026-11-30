"""URL shortener API.

Endpoints:
    GET  /          -- minimal HTML page, handy during a live demo
    POST /shorten   -- {"url": "..."} -> {"code": "...", "short_url": "..."}
    GET  /{code}    -- 302 redirect to the original URL
    GET  /health    -- liveness/readiness probe target
    GET  /metrics   -- Prometheus scrape target
"""

import os
import time
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel

from app import metrics
from app.store import store

APP_VERSION = os.getenv("APP_VERSION", "dev")
BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")

app = FastAPI(
    title="URL Shortener",
    description="A small URL shortener built to demonstrate a full CI/CD pipeline.",
    version=APP_VERSION,
)


class ShortenRequest(BaseModel):
    url: str


def _is_valid_url(candidate: str) -> bool:
    """Accept only absolute http(s) URLs with a hostname."""
    try:
        parsed = urlparse(candidate)
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


@app.middleware("http")
async def record_metrics(request: Request, call_next):
    """Time every request and record it against a low-cardinality label.

    The endpoint label uses the route *template* (e.g. "/{code}") rather than
    the raw path, so a million short codes do not become a million Prometheus
    time series.
    """
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start

    route = request.scope.get("route")
    endpoint = getattr(route, "path", None) or "unmatched"

    metrics.HTTP_REQUESTS.labels(
        method=request.method,
        endpoint=endpoint,
        status=str(response.status_code),
    ).inc()
    metrics.HTTP_DURATION.labels(
        method=request.method,
        endpoint=endpoint,
    ).observe(elapsed)

    return response


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def index() -> HTMLResponse:
    """A deliberately plain page so the demo has something visual."""
    return HTMLResponse(
        """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>URL Shortener</title>
  <style>
    :root { color-scheme: light dark; }
    body { font-family: system-ui, sans-serif; max-width: 34rem; margin: 4rem auto;
           padding: 0 1rem; line-height: 1.6; }
    h1 { font-size: 1.5rem; }
    form { display: flex; gap: .5rem; margin: 1.5rem 0; }
    input { flex: 1; padding: .6rem; font-size: 1rem; }
    button { padding: .6rem 1.2rem; font-size: 1rem; cursor: pointer; }
    #out { font-family: ui-monospace, monospace; word-break: break-all; }
    footer { margin-top: 3rem; font-size: .85rem; opacity: .7; }
  </style>
</head>
<body>
  <h1>URL Shortener</h1>
  <form id="f">
    <input id="u" type="url" placeholder="https://example.com/some/long/path" required>
    <button type="submit">Shorten</button>
  </form>
  <p id="out"></p>
  <footer>version <span id="v">?</span> &middot;
    <a href="/metrics">/metrics</a> &middot;
    <a href="/docs">/docs</a>
  </footer>
  <script>
    fetch('/health').then(r => r.json()).then(d => {
      document.getElementById('v').textContent = d.version;
    });
    document.getElementById('f').addEventListener('submit', async (e) => {
      e.preventDefault();
      const out = document.getElementById('out');
      const res = await fetch('/shorten', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({url: document.getElementById('u').value})
      });
      const data = await res.json();
      out.textContent = res.ok
        ? data.short_url
        : ('Error: ' + (data.detail || res.status));
    });
  </script>
</body>
</html>"""
    )


@app.get("/health", include_in_schema=False)
async def health() -> JSONResponse:
    """Liveness and readiness probe. Cheap on purpose -- no I/O."""
    return JSONResponse(
        {"status": "ok", "version": APP_VERSION, "urls_stored": store.count()}
    )


@app.get("/metrics", include_in_schema=False)
async def prometheus_metrics() -> Response:
    metrics.URLS_STORED.set(store.count())
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/shorten", status_code=201)
async def shorten(payload: ShortenRequest) -> dict:
    """Create (or return the existing) short code for a URL."""
    if not _is_valid_url(payload.url):
        raise HTTPException(
            status_code=400,
            detail="url must be an absolute http:// or https:// URL",
        )

    code = store.shorten(payload.url)
    metrics.URLS_SHORTENED.inc()
    return {"code": code, "short_url": f"{BASE_URL}/{code}", "url": payload.url}


# Declared last: a catch-all path parameter would otherwise shadow the
# fixed routes above.
@app.get("/{code}", include_in_schema=False)
async def redirect(code: str) -> RedirectResponse:
    target = store.resolve(code)
    if target is None:
        raise HTTPException(status_code=404, detail="unknown short code")
    metrics.REDIRECTS_SERVED.inc()
    return RedirectResponse(url=target, status_code=302)
