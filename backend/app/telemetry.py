"""Azure Monitor OpenTelemetry wiring (build brief section 13).

A no-op everywhere `APPLICATIONINSIGHTS_CONNECTION_STRING` isn't set -
local dev and CI never need Azure to run the app or its tests.

Privacy rule, non-negotiable: nothing recorded here ever carries question
text, answer text, or an IP address - only status labels and counts.
"""

from backend.app.config import Settings

_configured = False
_request_counter = None
_latency_histogram = None
_token_counter = None
_dropped_claims_counter = None
_error_counter = None


def configure(settings: Settings) -> None:
    global _configured
    if _configured:
        return
    _configured = True
    if not settings.applicationinsights_connection_string:
        return

    from azure.monitor.opentelemetry import configure_azure_monitor

    # Instruments FastAPI automatically (request count/duration/status
    # code as spans) - the counters below add the app-specific measures
    # that auto-instrumentation can't know about.
    configure_azure_monitor(connection_string=settings.applicationinsights_connection_string)
    _init_instruments()


def _init_instruments() -> None:
    global _request_counter, _latency_histogram, _token_counter
    global _dropped_claims_counter, _error_counter
    from opentelemetry import metrics

    meter = metrics.get_meter("health_assistant")
    _request_counter = meter.create_counter(
        "health_assistant.ask.requests", description="Total /api/ask requests, by status"
    )
    _latency_histogram = meter.create_histogram(
        "health_assistant.ask.latency_ms", unit="ms", description="/api/ask end-to-end latency"
    )
    _token_counter = meter.create_counter(
        "health_assistant.ask.tokens", description="Chat tokens used per question, by kind"
    )
    _dropped_claims_counter = meter.create_counter(
        "health_assistant.ask.dropped_claims",
        description="Model claims that verify_claims rejected",
    )
    _error_counter = meter.create_counter(
        "health_assistant.ask.errors", description="Unhandled errors in /api/ask"
    )


def record_ask(status: str, latency_ms: float, dropped_claims: int) -> None:
    if _request_counter is None or _latency_histogram is None or _dropped_claims_counter is None:
        return
    _request_counter.add(1, {"status": status})
    _latency_histogram.record(latency_ms, {"status": status})
    if dropped_claims:
        _dropped_claims_counter.add(dropped_claims)


def record_tokens(prompt_tokens: int, completion_tokens: int) -> None:
    if _token_counter is None:
        return
    _token_counter.add(prompt_tokens, {"kind": "prompt"})
    _token_counter.add(completion_tokens, {"kind": "completion"})


def record_error() -> None:
    if _error_counter is None:
        return
    _error_counter.add(1)
