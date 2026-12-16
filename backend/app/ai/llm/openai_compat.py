"""Adapter for any OpenAI-compatible /chat/completions API.

Covers OpenRouter (default), OpenAI, Azure OpenAI, Groq, Together, Ollama, LM Studio, vLLM.
Uses httpx directly, so no vendor SDK is needed.
"""
import time

import httpx

from app.ai.llm.base import LLMError, LLMResult

# Not every model behind OpenRouter supports structured output. We try the strictest mode
# first and step down when the provider rejects it, remembering the result per client.
JSON_MODES = ("json_schema", "json_object", "none")


class _HTTPStatus(Exception):
    """Non-2xx reply, kept separate so complete_json can decide whether to downgrade."""

    def __init__(self, status: int, message: str):
        super().__init__(f"HTTP {status}: {message}")
        self.status, self.message = status, message


class OpenAICompatibleClient:
    """Thin chat-completions client. The API key lives only in the HTTP headers."""

    def __init__(self, *, provider: str, base_url: str, model: str, api_key: str = "",
                 timeout_s: float = 15, temperature: float = 0, max_tokens: int = 400,
                 headers: dict | None = None, transport: httpx.BaseTransport | None = None):
        self.provider, self.model = provider, model
        self.temperature, self.max_tokens = temperature, max_tokens
        h = {"Content-Type": "application/json", **(headers or {})}
        if api_key:
            h["Authorization"] = f"Bearer {api_key}"
        self._http = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout_s, headers=h, transport=transport)
        self._json_mode = JSON_MODES[0]

    def __repr__(self) -> str:
        return f"OpenAICompatibleClient(provider={self.provider!r}, model={self.model!r})"

    # ---- public -------------------------------------------------------------------------
    def complete_text(self, system: str, user: str) -> LLMResult:
        """Plain text completion."""
        try:
            return self._post(system, user, None, None)
        except _HTTPStatus as e:
            raise LLMError(str(e)[:300]) from e

    def complete_json(self, system: str, user: str, schema: dict, name: str = "result") -> LLMResult:
        """JSON completion, stepping down json_schema → json_object → prompt-only if rejected."""
        start = JSON_MODES.index(self._json_mode)
        for mode in JSON_MODES[start:]:
            rf = None
            if mode == "json_schema":
                rf = {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}}
            elif mode == "json_object":
                rf = {"type": "json_object"}
            try:
                res = self._post(system, user, rf, mode)
                self._json_mode = mode
                return res
            except _HTTPStatus as e:
                # 400/404/422 usually mean "this model can't do response_format": try the next mode.
                # Auth, rate-limit and server errors won't be fixed by downgrading.
                if e.status in (400, 404, 422) and mode != "none":
                    continue
                raise LLMError(str(e)[:300]) from e
        raise LLMError("no JSON mode accepted")  # unreachable: "none" either returns or raises

    # ---- internals ----------------------------------------------------------------------
    def _post(self, system: str, user: str, response_format: dict | None, mode: str | None) -> LLMResult:
        body = {"model": self.model, "temperature": self.temperature, "max_tokens": self.max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if response_format:
            body["response_format"] = response_format
        t0 = time.perf_counter()
        try:
            r = self._http.post("/chat/completions", json=body)
        except httpx.TimeoutException as e:
            raise LLMError("timeout") from e
        except httpx.HTTPError as e:
            raise LLMError(f"network error: {type(e).__name__}") from e
        ms = int((time.perf_counter() - t0) * 1000)
        if r.status_code >= 400:
            raise _HTTPStatus(r.status_code, _error_message(r))
        try:
            data = r.json()
        except ValueError as e:
            raise LLMError("reply was not JSON") from e
        if isinstance(data, dict) and data.get("error"):          # OpenRouter can return 200 + error
            err = data["error"]
            raise LLMError(f"provider error: {err.get('message', err) if isinstance(err, dict) else err}"[:300])
        try:
            text = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as e:
            raise LLMError("malformed reply: no choices[0].message.content") from e
        usage = data.get("usage") or {}
        return LLMResult(text=text, provider=self.provider, model=data.get("model") or self.model, latency_ms=ms,
                         input_tokens=usage.get("prompt_tokens"), output_tokens=usage.get("completion_tokens"),
                         json_mode=mode)


def _error_message(r: httpx.Response) -> str:
    """Pull a readable message out of an error body without echoing request headers."""
    try:
        err = r.json().get("error")
        if isinstance(err, dict):
            return str(err.get("message") or err)[:200]
        if err:
            return str(err)[:200]
    except ValueError:
        pass
    return r.text[:200]
