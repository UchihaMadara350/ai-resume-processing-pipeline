import threading
import time


class ProviderState:
    def __init__(
        self,
        name,
        call,
        priority=100,
        max_concurrent=1,
        cooldown_seconds=120,
    ):
        self.name = name
        self.call = call
        self.priority = priority
        self.max_concurrent = max_concurrent
        self.cooldown_seconds = cooldown_seconds

        self.consecutive_failures = 0
        self.cooldown_until = 0.0

        self.total_successes = 0
        self.total_failures = 0

        self.active_requests = 0
        self.latency_ema = None
        self.last_error = None

        self.lock = threading.Lock()
        self.semaphore = threading.BoundedSemaphore(
            max_concurrent
        )

    def is_available(self):
        with self.lock:
            return (
                time.monotonic() >= self.cooldown_until
                and self.active_requests < self.max_concurrent
            )

    def load_ratio(self):
        with self.lock:
            if self.max_concurrent <= 0:
                return 1.0

            return self.active_requests / self.max_concurrent

    def score(self):
        with self.lock:
            if self.max_concurrent <= 0:
                load_ratio = 1.0
            else:
                load_ratio = (
                    self.active_requests
                    / self.max_concurrent
                )

            latency_penalty = (
                self.latency_ema * 0.25
                if self.latency_ema is not None
                else 0.0
            )

            failure_penalty = (
                self.consecutive_failures * 10.0
            )

            load_penalty = load_ratio * 50.0

            return (
                self.priority
                + load_penalty
                + latency_penalty
                + failure_penalty
            )

    def acquire(self, timeout=0):
        acquired = self.semaphore.acquire(
            timeout=timeout
        )

        if not acquired:
            return False

        with self.lock:
            self.active_requests += 1

        return True

    def release(self):
        with self.lock:
            self.active_requests = max(
                0,
                self.active_requests - 1,
            )

        self.semaphore.release()

    def record_success(self, latency):
        with self.lock:
            self.consecutive_failures = 0
            self.cooldown_until = 0.0
            self.last_error = None
            self.total_successes += 1

            if self.latency_ema is None:
                self.latency_ema = latency
            else:
                self.latency_ema = (
                    self.latency_ema * 0.7
                    + latency * 0.3
                )

    def record_failure(self, error):
        message = str(error)

        with self.lock:
            self.consecutive_failures += 1
            self.total_failures += 1
            self.last_error = message

            lower = message.lower()

            rate_limited = any(
                marker in lower
                for marker in (
                    "429",
                    "rate limit",
                    "too many requests",
                    "resource_exhausted",
                    "tokens per minute",
                    "requests per minute",
                    "quota",
                )
            )

            if rate_limited:
                cooldown = max(
                    self.cooldown_seconds,
                    60,
                )
            elif self.consecutive_failures >= 2:
                cooldown = self.cooldown_seconds
            else:
                cooldown = 15

            self.cooldown_until = (
                time.monotonic() + cooldown
            )

    def health(self):
        with self.lock:
            now = time.monotonic()

            remaining_cooldown = max(
                0.0,
                self.cooldown_until - now,
            )

            if self.max_concurrent <= 0:
                load_ratio = 1.0
            else:
                load_ratio = (
                    self.active_requests
                    / self.max_concurrent
                )

            available = (
                now >= self.cooldown_until
                and self.active_requests
                < self.max_concurrent
            )

            return {
                "available": available,
                "active_requests": self.active_requests,
                "max_concurrent": self.max_concurrent,
                "load_ratio": round(
                    load_ratio,
                    3,
                ),
                "latency_ema": (
                    round(self.latency_ema, 2)
                    if self.latency_ema is not None
                    else None
                ),
                "successes": self.total_successes,
                "failures": self.total_failures,
                "consecutive_failures": (
                    self.consecutive_failures
                ),
                "cooldown_seconds_remaining": round(
                    remaining_cooldown,
                    2,
                ),
                "last_error": self.last_error,
            }


class AIRouter:
    def __init__(
        self,
        providers,
        validator=None,
        selection_retry_seconds=2,
    ):
        self.providers = list(providers)
        self.validator = validator
        self.selection_retry_seconds = (
            selection_retry_seconds
        )

    def _available_providers(self):
        return [
            provider
            for provider in self.providers
            if provider.is_available()
        ]

    def _select_provider(self):
        available = self._available_providers()

        if not available:
            return None

        return min(
            available,
            key=lambda provider: provider.score(),
        )

    def generate(self, prompt):
        errors = []
        attempted = set()

        while len(attempted) < len(self.providers):
            provider = self._select_provider()

            if provider is None:
                print(
                    "All providers are temporarily unavailable. "
                    f"Waiting {self.selection_retry_seconds}s..."
                )

                time.sleep(
                    self.selection_retry_seconds
                )
                continue

            if provider.name in attempted:
                continue

            attempted.add(provider.name)

            if not provider.acquire(timeout=0):
                continue

            try:
                print(
                    f"Trying {provider.name} "
                    f"(load={provider.load_ratio():.2f})..."
                )

                start = time.perf_counter()

                result = provider.call(prompt)

                latency = (
                    time.perf_counter() - start
                )

                if not result:
                    raise ValueError(
                        f"{provider.name} returned "
                        "empty content."
                    )

                if self.validator is not None:
                    self.validator(result)

                provider.record_success(
                    latency
                )

                print(
                    f"{provider.name} succeeded "
                    f"({latency:.2f}s)."
                )

                return result

            except Exception as error:
                provider.record_failure(error)

                errors.append(
                    f"{provider.name}: {error}"
                )

                print(
                    f"{provider.name} failed: {error}"
                )

            finally:
                provider.release()

        raise RuntimeError(
            "All AI providers failed:\n"
            + "\n".join(errors)
        )

    def health(self):
        return {
            provider.name: provider.health()
            for provider in self.providers
        }
