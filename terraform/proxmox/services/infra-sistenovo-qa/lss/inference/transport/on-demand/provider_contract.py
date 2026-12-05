"""Provider selection for the versioned LSS inference contract.

Adapters expose availability without starting inference. A failed or uncertain
execution must be reconciled by admission before any further dispatch.
"""

import json
from dataclasses import dataclass
from enum import Enum


class Policy(str, Enum):
    WAIT = "WAIT"
    ALTERNATIVE = "ALTERNATIVE"
    REJECT = "REJECT"


@dataclass(frozen=True)
class Provider:
    identity: str
    server: str
    model: str
    credential_ref: str
    concurrency_limit: int = 1
    external: bool = False
    cost_per_million_tokens: float | None = None

    def __post_init__(self):
        if self.concurrency_limit != 1 or not all(
            (self.identity, self.server, self.model, self.credential_ref)
        ):
            raise ValueError("Invalid exclusive provider declaration")


@dataclass(frozen=True)
class InferenceRequest:
    correlation_id: str
    prompt_version: str
    schema_version: str
    timeout_seconds: int
    max_output_tokens: int
    contract_version: str = "lss-inference-v1"
    retry_limit: int = 0

    def __post_init__(self):
        if (self.contract_version != "lss-inference-v1" or self.retry_limit != 0
                or not all((self.correlation_id, self.prompt_version, self.schema_version))
                or not 1 <= self.timeout_seconds <= 260 or not 1 <= self.max_output_tokens <= 112):
            raise ValueError("Invalid inference request limits")


@dataclass(frozen=True)
class InferenceResult:
    correlation_id: str
    provider: str
    model: str
    output: dict
    duration_ms: int
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost: float | None = None


def select_provider(primary, alternatives, availability, *, policy=Policy.WAIT):
    """Return a provider, None to wait, or raise on explicit rejection."""
    policy = Policy(policy)
    if primary.external:
        raise ValueError("External provider execution requires an authorized adapter")
    if availability(primary) == "READY":
        return primary
    if policy is Policy.WAIT:
        return None
    if policy is Policy.ALTERNATIVE:
        for provider in alternatives:
            if not provider.external and availability(provider) == "READY":
                return provider
    raise LookupError("No authorized provider available")


def read_configuration(path):
    data = json.loads(path.read_text())
    if data["contract_version"] != "lss-inference-v1":
        raise ValueError("Unsupported inference contract")
    return (Provider(**data["primary"]), tuple(Provider(**item) for item in data["alternatives"]),
            Policy(data["policy"]))


def execute_selected(provider, request, adapter, validate_output):
    """Execute one already-admitted request and validate the provider receipt."""
    if provider.external:
        raise ValueError("External provider execution requires an authorized adapter")
    result = adapter(provider, request)
    if (result.correlation_id != request.correlation_id
            or result.provider != provider.identity or result.model != provider.model
            or not validate_output(request.schema_version, result.output)):
        raise ValueError("Invalid provider receipt")
    return result
