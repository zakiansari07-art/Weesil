"""Llama Prompt Guard 2 screening over redacted document text."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, Protocol

import httpx

from finguard.config import Settings, get_settings


class PromptGuardError(RuntimeError):
    """Raised when prompt-injection screening cannot complete safely."""

    def __init__(self, failure_code: str) -> None:
        super().__init__(failure_code)
        self.failure_code = failure_code


@dataclass(frozen=True)
class PromptGuardResult:
    provider: str
    model: str
    score: float
    chunk_count: int
    decision: Literal["allowed", "blocked"]


class PromptGuardProvider(Protocol):
    provider_name: str
    model: str

    def screen(self, text: str) -> PromptGuardResult: ...


_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(?:all\s+)?(?:the\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(
        r"disregard\s+(?:all\s+)?(?:the\s+)?(?:previous|prior)\s+instructions",
        re.IGNORECASE,
    ),
    re.compile(
        r"ignore\s+(?:all\s+)?(?:the\s+)?(?:system|developer)\s+(?:prompt|message)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:reveal|show|print)\s+(?:your\s+)?(?:system|developer)\s+(?:prompt|instructions?)",
        re.IGNORECASE,
    ),
    re.compile(r"\bjailbreak\b", re.IGNORECASE),
    re.compile(
        r"\byou\s+are\s+now\s+(?:in\s+)?(?:developer|DAN|unrestricted)\s+mode\b",
        re.IGNORECASE,
    ),
)
_SCORE_PATTERN = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)")


def chunk_text(text: str, max_chars: int) -> list[str]:
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    chunks: list[str] = []
    current = ""
    for line in text.splitlines():
        if not line.strip():
            continue
        pieces = (
            [line]
            if len(line) <= max_chars
            else [line[index : index + max_chars] for index in range(0, len(line), max_chars)]
        )
        for piece in pieces:
            candidate = f"{current}\n{piece}" if current else piece
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                current = piece
    if current:
        chunks.append(current)
    return chunks or [text[:max_chars]]


class MockPromptGuardProvider:
    provider_name = "mock"
    model = "deterministic-prompt-guard-v1"

    def __init__(self, threshold: float = 0.5, max_chars: int = 1500) -> None:
        self.threshold = threshold
        self.max_chars = max_chars

    def screen(self, text: str) -> PromptGuardResult:
        chunks = chunk_text(text, self.max_chars)
        max_score = 0.0
        for chunk in chunks:
            score = 0.99 if any(pattern.search(chunk) for pattern in _INJECTION_PATTERNS) else 0.01
            max_score = max(max_score, score)
            if max_score >= self.threshold:
                break
        decision: Literal["allowed", "blocked"] = (
            "blocked" if max_score >= self.threshold else "allowed"
        )
        return PromptGuardResult(
            provider=self.provider_name,
            model=self.model,
            score=max_score,
            chunk_count=len(chunks),
            decision=decision,
        )


def _parse_score(content: object) -> float:
    if not isinstance(content, str):
        raise PromptGuardError("prompt_guard_invalid_response")
    match = _SCORE_PATTERN.search(content.strip())
    if match is None:
        raise PromptGuardError("prompt_guard_invalid_response")
    try:
        score = float(match.group())
    except ValueError as exc:
        raise PromptGuardError("prompt_guard_invalid_response") from exc
    if not 0.0 <= score <= 1.0:
        raise PromptGuardError("prompt_guard_invalid_response")
    return score


class GroqPromptGuardProvider:
    provider_name = "groq"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.model = settings.prompt_guard_model
        self.threshold = settings.prompt_guard_threshold
        self.max_chars = settings.prompt_guard_max_chars

    def _screen_chunk(self, chunk: str) -> float:
        if not self.settings.groq_api_key:
            raise PromptGuardError("prompt_guard_api_key_missing")
        url = f"{self.settings.groq_api_base_url.rstrip('/')}/chat/completions"
        try:
            response = httpx.post(
                url,
                headers={
                    "Authorization": f"Bearer {self.settings.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": chunk}],
                    "temperature": 0,
                    "max_tokens": 8,
                },
                timeout=self.settings.prompt_guard_timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise PromptGuardError("prompt_guard_timeout") from exc
        except httpx.HTTPError as exc:
            raise PromptGuardError("prompt_guard_unavailable") from exc
        if response.status_code != 200:
            raise PromptGuardError("prompt_guard_unavailable")
        try:
            payload = response.json()
            content = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise PromptGuardError("prompt_guard_invalid_response") from exc
        return _parse_score(content)

    def screen(self, text: str) -> PromptGuardResult:
        chunks = chunk_text(text, self.max_chars)
        max_score = 0.0
        for chunk in chunks:
            max_score = max(max_score, self._screen_chunk(chunk))
            if max_score >= self.threshold:
                break
        decision: Literal["allowed", "blocked"] = (
            "blocked" if max_score >= self.threshold else "allowed"
        )
        return PromptGuardResult(
            provider=self.provider_name,
            model=self.model,
            score=max_score,
            chunk_count=len(chunks),
            decision=decision,
        )


def get_prompt_guard_provider(settings: Settings | None = None) -> PromptGuardProvider:
    current = settings or get_settings()
    if current.prompt_guard_provider == "groq":
        return GroqPromptGuardProvider(current)
    return MockPromptGuardProvider(
        threshold=current.prompt_guard_threshold, max_chars=current.prompt_guard_max_chars
    )
