"""Registry of available collectors, keyed by JobSource.key."""

from app.collectors.arbeitnow import ArbeitnowCollector
from app.collectors.base import BaseCollector, CollectorError
from app.collectors.greenhouse import GreenhouseCollector
from app.collectors.http import HttpClient, HttpRequestError

COLLECTORS: dict[str, type[BaseCollector]] = {
    ArbeitnowCollector.key: ArbeitnowCollector,
    GreenhouseCollector.key: GreenhouseCollector,
}

__all__ = [
    "COLLECTORS",
    "ArbeitnowCollector",
    "BaseCollector",
    "CollectorError",
    "GreenhouseCollector",
    "HttpClient",
    "HttpRequestError",
]
