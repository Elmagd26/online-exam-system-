"""
Prometheus Metrics + Request Logging Middleware
Tracks: request count, response time, error rate, active requests
"""
import time
from fastapi import Request, Response
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from starlette.middleware.base import BaseHTTPMiddleware
from app.logger import logger

# ── Prometheus metrics ────────────────────────────────────────────────────────

REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP request count",
    ["method", "endpoint", "status_code"]
)

REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "endpoint"],
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0]
)

ACTIVE_REQUESTS = Gauge(
    "http_active_requests",
    "Number of currently active HTTP requests"
)

ERROR_COUNT = Counter(
    "http_errors_total",
    "Total HTTP error count (4xx + 5xx)",
    ["method", "endpoint", "status_code"]
)

AUTH_EVENTS = Counter(
    "auth_events_total",
    "Authentication events",
    ["event_type"]   # login_success, login_failure, register, token_invalid
)

CACHE_HITS = Counter("cache_hits_total", "Total Redis cache hits")
CACHE_MISSES = Counter("cache_misses_total", "Total Redis cache misses")


# ── Request logging middleware ────────────────────────────────────────────────

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        ACTIVE_REQUESTS.inc()

        # Shorten path for metrics label (avoid high cardinality)
        path = request.url.path
        method = request.method

        try:
            response: Response = await call_next(request)
            duration = time.time() - start_time
            status = response.status_code

            # Prometheus
            REQUEST_COUNT.labels(method=method, endpoint=path, status_code=str(status)).inc()
            REQUEST_DURATION.labels(method=method, endpoint=path).observe(duration)
            if status >= 400:
                ERROR_COUNT.labels(method=method, endpoint=path, status_code=str(status)).inc()

            # Structured log
            level = "WARNING" if status >= 400 else "INFO"
            log_fn = logger.warning if status >= 400 else logger.info
            log_fn(
                f"{method} {path} → {status} | {duration * 1000:.1f}ms"
            )
            return response

        except Exception as exc:
            duration = time.time() - start_time
            logger.error(f"{method} {path} → EXCEPTION after {duration*1000:.1f}ms | {type(exc).__name__}: {exc}")
            ERROR_COUNT.labels(method=method, endpoint=path, status_code="500").inc()
            raise
        finally:
            ACTIVE_REQUESTS.dec()


def metrics_response():
    """Return Prometheus metrics as plain text."""
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST
    )
