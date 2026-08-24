import threading
import time


class ProviderState:
    def __init__(
        self,
        name,
        call,
        priority=100,
        cooldown_seconds=300,
    ):
        self.name = name
        self.call = call
        self.priority = priority
        self.cooldown_seconds = cooldown_seconds

        self.consecutive_failures = 0
        self.cooldown_until = 0.0
        self.last_error = None
        self.total_successes = 0
        self.total_failures = 0
        self.lock = threading.Lock()

    def is_available(self):
        with self.lock:
            return time.monotonic() >= self.cooldown_until

    def record_success(self):
        with self.lock:
            self.consecutive_failures = 0
            self.cooldown_until = 0.0
            self.last_error = None
            self.total_successes += 1

    def record_failure(self, error):
        with self.lock:
            self.consecutive_failures += 1
            self.total_failures += 1
            self.last_error = str(error)

            if self.consecutive_failures >= 2:
                self.cooldown_until = (
                    time.monotonic() + self.cooldown_seconds
                )


class AIRouter:
    def __init__(self, providers, validator=None):
        self.providers = sorted(
            providers,
            key=lambda provider: provider.priority,
        )
        self.validator = validator

    def generate(self, prompt):
        errors = []

        for provider in self.providers:
            if not provider.is_available():
                print(
                    f"Skipping {provider.name}: "
                    "provider in cooldown."
                )
                continue

            try:
                print(f"Trying {provider.name}...")

                start = time.perf_counter()
                result = provider.call(prompt)
                latency = time.perf_counter() - start

                if not result:
                    raise ValueError(
                        f"{provider.name} returned empty content."
                    )

                if self.validator is not None:
                    self.validator(result)

                provider.record_success()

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

        raise RuntimeError(
            "All AI providers failed:\n"
            + "\n".join(errors)
        )

    def health(self):
        result = {}

        for provider in self.providers:
            with provider.lock:
                result[provider.name] = {
                    "available": provider.is_available(),
                    "failures": provider.total_failures,
                    "successes": provider.total_successes,
                    "consecutive_failures": (
                        provider.consecutive_failures
                    ),
                    "last_error": provider.last_error,
                }

        return result
