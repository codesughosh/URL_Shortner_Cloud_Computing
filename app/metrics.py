"""Prometheus metrics definitions.

Three families, chosen to cover the RED method (Rate, Errors, Duration) plus
one business metric that proves the app is doing real work.
"""

from prometheus_client import Counter, Gauge, Histogram

# Rate + Errors: one counter sliced by endpoint and status code.
HTTP_REQUESTS = Counter(
    "http_requests_total",
    "Total HTTP requests received",
    ["method", "endpoint", "status"],
)

# Duration: buckets tuned for a fast API. The top bucket catches anything slow.
HTTP_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "endpoint"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)

# Business metrics: what the service actually achieved, not just how it ran.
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
