"""Shared model request rate limiting and retry helpers for benchmark runners."""

from collections import deque
import threading
import time
from typing import Any


class MinuteRateLimiter:
    """Thread-safe sliding-window limiter capping model requests per minute."""

    def __init__(self, max_calls: int = 5, period: float = 60.0) -> None:
        """Initializes the limiter with a call budget per rolling period.

        Args:
            max_calls: Maximum requests allowed within one period.
            period: Window length in seconds.
        """
        self._max_calls = max_calls
        self._period = period
        self._lock = threading.Lock()
        self._calls: deque[float] = deque()

    def acquire(self) -> None:
        """Blocks until a request slot is available, then reserves it."""
        while True:
            with self._lock:
                now = time.monotonic()
                while self._calls and now - self._calls[0] >= self._period:
                    self._calls.popleft()
                if len(self._calls) < self._max_calls:
                    self._calls.append(now)
                    return
                wait = self._period - (now - self._calls[0]) + 0.05
            time.sleep(max(wait, 0.05))


def is_rate_limit(exc: Exception) -> bool:
    """Detects provider rate-limit errors across SDK message formats."""
    text = str(exc).lower()
    return "429" in text or "rate limit" in text or "rate_limit" in text


class RetryingRunnable:
    """Runnable wrapper applying a shared limiter and retrying rate limits."""

    def __init__(
        self,
        inner: Any,
        limiter: MinuteRateLimiter,
        max_retries: int = 5,
    ) -> None:
        """Wraps a runnable with rate limiting and bounded retry.

        Args:
            inner: LangChain runnable exposing ``invoke``.
            limiter: Shared request limiter.
            max_retries: Retry attempts after a rate-limit error.
        """
        self._inner = inner
        self._limiter = limiter
        self._max_retries = max_retries

    def invoke(self, *args: Any, **kwargs: Any) -> Any:
        """Invokes the wrapped runnable under the limiter with backoff retry."""
        for attempt in range(self._max_retries + 1):
            self._limiter.acquire()
            try:
                return self._inner.invoke(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001
                if attempt >= self._max_retries or not is_rate_limit(exc):
                    raise
                time.sleep(15 * (attempt + 1))
        raise RuntimeError("unreachable")

    def __getattr__(self, name: str) -> Any:
        """Delegates attributes not defined on the wrapper to the inner runnable."""
        return getattr(self._inner, name)


class RetryingModel(RetryingRunnable):
    """Chat model wrapper preserving bind_tools and structured output chains."""

    def bind_tools(self, tools: Any, **kwargs: Any) -> "RetryingModel":
        """Binds tools and re-wraps the resulting runnable."""
        return RetryingModel(
            self._inner.bind_tools(tools, **kwargs),
            self._limiter,
            self._max_retries,
        )

    def with_structured_output(self, schema: Any, **kwargs: Any) -> RetryingRunnable:
        """Requests structured output and wraps the resulting runnable."""
        return RetryingRunnable(
            self._inner.with_structured_output(schema, **kwargs),
            self._limiter,
            self._max_retries,
        )
