"""Provider-neutral LLM interface. Pipeline code talks only to this, never to a vendor SDK."""
from dataclasses import asdict, dataclass
from typing import Protocol


class LLMError(Exception):
    """Any failure talking to the model (timeout, HTTP error, malformed reply). Callers fall back."""


@dataclass
class LLMResult:
    """The model's text plus the facts we record in the audit log."""

    text: str
    provider: str
    model: str
    latency_ms: int
    input_tokens: int | None = None
    output_tokens: int | None = None
    json_mode: str | None = None
    cached: bool = False             # served from the demo cache (no model call made)

    def meta(self) -> dict:
        """Everything except the text, for analysis/audit records."""
        d = asdict(self)
        d.pop("text")
        return d


class LLMClient(Protocol):
    """What every provider adapter offers."""

    provider: str
    model: str

    def complete_json(self, system: str, user: str, schema: dict, name: str = "result") -> LLMResult:
        """Ask for a JSON object matching schema (best effort; callers still validate)."""
        ...

    def complete_text(self, system: str, user: str) -> LLMResult:
        """Ask for free text."""
        ...
