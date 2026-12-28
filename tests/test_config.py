import pytest
from finguard.config import Settings


def test_database_url_uses_explicit_url_when_provided(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://explicit/db")
    monkeypatch.setenv("DATABASE_HOST", "ignored.example.test")
    monkeypatch.delenv("DATABASE_USER", raising=False)
    monkeypatch.delenv("DATABASE_PASSWORD", raising=False)

    assert Settings.from_environment().database_url == "postgresql+psycopg://explicit/db"


def test_database_url_can_be_built_from_secret_injected_components(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_HOST", "db.example.test")
    monkeypatch.setenv("DATABASE_PORT", "5433")
    monkeypatch.setenv("DATABASE_NAME", "finguard-prod")
    monkeypatch.setenv("DATABASE_USER", "finguard-admin")
    monkeypatch.setenv("DATABASE_PASSWORD", "p@ss:/word")

    assert Settings.from_environment().database_url == (
        "postgresql+psycopg://finguard-admin:p%40ss%3A%2Fword@db.example.test:5433/finguard-prod"
    )


def test_database_host_requires_secret_injected_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_HOST", "db.example.test")
    monkeypatch.delenv("DATABASE_USER", raising=False)
    monkeypatch.delenv("DATABASE_PASSWORD", raising=False)

    with pytest.raises(ValueError, match="DATABASE_USER and DATABASE_PASSWORD"):
        Settings.from_environment()


def test_extraction_settings_read_from_environment_with_compatibility_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("MOCK_EXTRACTION_FIXTURE", raising=False)
    monkeypatch.setenv("MOCK_TEXTRACT_FIXTURE", "grn")
    monkeypatch.setenv("EXTRACTION_TIMEOUT_SECONDS", "45")
    settings = Settings.from_environment()
    assert settings.mock_extraction_fixture == "grn"
    assert settings.extraction_timeout_seconds == 45

    monkeypatch.setenv("MOCK_EXTRACTION_FIXTURE", "invoice")
    monkeypatch.setenv("EXTRACTION_TIMEOUT_SECONDS", "12.5")
    settings = Settings.from_environment()
    assert settings.mock_extraction_fixture == "invoice"
    assert settings.extraction_timeout_seconds == 12.5


def test_extraction_timeout_must_be_positive() -> None:
    with pytest.raises(ValueError, match="timeout settings must be positive"):
        Settings(extraction_timeout_seconds=0)


def test_prompt_guard_settings_are_validated() -> None:
    with pytest.raises(ValueError, match="PROMPT_GUARD_PROVIDER"):
        Settings(prompt_guard_provider="invalid")
    with pytest.raises(ValueError, match="PROMPT_GUARD_THRESHOLD"):
        Settings(prompt_guard_threshold=0)
    with pytest.raises(ValueError, match="PROMPT_GUARD_MAX_CHARS"):
        Settings(prompt_guard_max_chars=10)
    with pytest.raises(ValueError, match="timeout settings must be positive"):
        Settings(prompt_guard_timeout_seconds=0)


def test_prompt_guard_settings_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROMPT_GUARD_PROVIDER", "groq")
    monkeypatch.setenv("PROMPT_GUARD_MODEL", "meta-llama/llama-prompt-guard-2-86m")
    monkeypatch.setenv("PROMPT_GUARD_THRESHOLD", "0.7")
    monkeypatch.setenv("PROMPT_GUARD_TIMEOUT_SECONDS", "4.5")
    monkeypatch.setenv("PROMPT_GUARD_MAX_CHARS", "1200")
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    monkeypatch.setenv("GROQ_API_BASE_URL", "https://groq.example.test/openai/v1")

    settings = Settings.from_environment()

    assert settings.prompt_guard_provider == "groq"
    assert settings.prompt_guard_model == "meta-llama/llama-prompt-guard-2-86m"
    assert settings.prompt_guard_threshold == 0.7
    assert settings.prompt_guard_timeout_seconds == 4.5
    assert settings.prompt_guard_max_chars == 1200
    assert settings.groq_api_key == "test-groq-key"
    assert settings.groq_api_base_url == "https://groq.example.test/openai/v1"
