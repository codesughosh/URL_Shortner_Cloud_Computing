"""Unit tests for the URL shortener API.

Covers the five behaviours a reviewer will ask about:
  1. shortening returns a usable code
  2. the same URL twice returns the same code (idempotency)
  3. a valid code redirects to the original URL
  4. an unknown code returns 404
  5. a malformed URL returns 400
...plus health and metrics, which the Kubernetes and Prometheus setup depend on.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store

LONG_URL = "https://example.com/a/very/long/path?with=query&and=params"


@pytest.fixture
def client():
    """Fresh store per test, so cases cannot leak into one another."""
    store.clear()
    with TestClient(app) as c:
        yield c
    store.clear()


# --- 1. shortening works ---------------------------------------------------

def test_shorten_returns_a_code(client):
    response = client.post("/shorten", json={"url": LONG_URL})

    assert response.status_code == 201
    body = response.json()
    assert body["url"] == LONG_URL
    assert len(body["code"]) == 7
    assert body["short_url"].endswith(body["code"])


# --- 2. idempotency --------------------------------------------------------

def test_same_url_returns_same_code(client):
    first = client.post("/shorten", json={"url": LONG_URL}).json()["code"]
    second = client.post("/shorten", json={"url": LONG_URL}).json()["code"]

    assert first == second
    assert store.count() == 1, "the same URL must not create a second entry"


def test_different_urls_get_different_codes(client):
    a = client.post("/shorten", json={"url": "https://example.com/one"}).json()["code"]
    b = client.post("/shorten", json={"url": "https://example.com/two"}).json()["code"]

    assert a != b


# --- 3. redirect works -----------------------------------------------------

def test_valid_code_redirects(client):
    code = client.post("/shorten", json={"url": LONG_URL}).json()["code"]

    response = client.get(f"/{code}", follow_redirects=False)

    assert response.status_code == 302
    assert response.headers["location"] == LONG_URL


# --- 4. unknown code 404s --------------------------------------------------

def test_unknown_code_returns_404(client):
    response = client.get("/doesnot", follow_redirects=False)

    assert response.status_code == 404
    assert response.json()["detail"] == "unknown short code"


# --- 5. bad input 400s -----------------------------------------------------

@pytest.mark.parametrize(
    "bad_url",
    [
        "not-a-url",
        "ftp://example.com/file",   # wrong scheme
        "https://",                 # no host
        "",
        "javascript:alert(1)",      # would be an open-redirect hazard
    ],
)
def test_malformed_url_returns_400(client, bad_url):
    response = client.post("/shorten", json={"url": bad_url})

    assert response.status_code == 400


def test_missing_url_field_returns_422(client):
    """FastAPI's own schema validation fires before our check."""
    assert client.post("/shorten", json={}).status_code == 422


# --- infrastructure endpoints ---------------------------------------------

def test_health_reports_ok(client):
    body = client.get("/health").json()

    assert body["status"] == "ok"
    assert "version" in body
    assert body["urls_stored"] == 0


def test_metrics_exposes_prometheus_format(client):
    client.post("/shorten", json={"url": LONG_URL})

    response = client.get("/metrics")

    assert response.status_code == 200
    assert "http_requests_total" in response.text
    assert "urls_shortened_total" in response.text
    assert "http_request_duration_seconds" in response.text


def test_index_page_renders(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "URL Shortener" in response.text
