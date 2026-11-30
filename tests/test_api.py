"""Tests for the URL shortener API."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store

LONG_URL = "https://example.com/a/very/long/path?with=query"


@pytest.fixture
def client():
    store.clear()
    with TestClient(app) as c:
        yield c
    store.clear()


def test_shorten_returns_a_code(client):
    response = client.post("/shorten", json={"url": LONG_URL})

    assert response.status_code == 201
    assert len(response.json()["code"]) == 7


def test_same_url_returns_same_code(client):
    first = client.post("/shorten", json={"url": LONG_URL}).json()["code"]
    second = client.post("/shorten", json={"url": LONG_URL}).json()["code"]

    assert first == second
    assert store.count() == 1


def test_valid_code_redirects(client):
    code = client.post("/shorten", json={"url": LONG_URL}).json()["code"]

    response = client.get(f"/{code}", follow_redirects=False)

    assert response.status_code == 302
    assert response.headers["location"] == LONG_URL


def test_unknown_code_returns_404(client):
    response = client.get("/doesnot", follow_redirects=False)

    assert response.status_code == 404


def test_malformed_url_returns_400(client):
    assert client.post("/shorten", json={"url": "not-a-url"}).status_code == 400
    assert client.post("/shorten", json={"url": "ftp://example.com"}).status_code == 400


def test_health_and_metrics(client):
    client.post("/shorten", json={"url": LONG_URL})

    assert client.get("/health").json()["status"] == "ok"
    assert "http_requests_total" in client.get("/metrics").text
