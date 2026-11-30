"""Prometheus metrics: rate, errors, duration, plus what the app achieved."""

from prometheus_client import Counter, Gauge, Histogram

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "Total HTTP requests received",
    ["method", "endpoint", "status"],
)

HTTP_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "endpoint"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)

URLS_SHORTENED = Counter(
    "urls_shortened_total",
    "Total URLs successfully shortened",
)

REDIRECTS_SERVED = Counter(
    "redirects_total",
    "Total successful redirects served",
)

URLS_STORED = Gauge(
    "urls_stored",
    "Number of URLs currently held in the store",
)
