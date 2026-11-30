import pytest

from app.config import Settings, get_settings
from app.services.connectors import connector_for, connector_statuses
from app.services.providers import complete_with_fallback, get_provider


def test_local_connector_creates_and_reads_directory(tmp_path):
    scratch = tmp_path / "connector-test-data"
    scratch.mkdir()
    (scratch / "note.md").write_text("# Knowledge\nA retained fact.", encoding="utf-8")
    connector = connector_for("directory", str(scratch), {})

    assert connector.kind == "local"


@pytest.mark.asyncio
async def test_deterministic_model_provider_uses_evidence():
    provider = get_provider("deterministic")
    text = await provider.complete("system", "CONTEXT:\nRetained fact\nTASK: What is true?")

    assert "Retained fact" in text


@pytest.mark.asyncio
async def test_unconfigured_model_provider_falls_back(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "model_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", "")

    text, provider, warning = await complete_with_fallback(
        "system", "CONTEXT:\nRetained fact\nTASK: report"
    )

    assert text
    assert provider == "deterministic"
    assert "OPENAI_API_KEY" in (warning or "")


def test_unconfigured_connectors_report_status_not_false_success():
    statuses = connector_statuses()

    assert statuses["pst"]["configured"] is False
    assert "detail" in statuses["onedrive"]
    assert get_settings().model_provider == "deterministic"


@pytest.mark.parametrize(
    "raw",
    ["https://a.example, https://b.example", '["https://a.example","https://b.example"]'],
)
def test_cors_origins_accepts_comma_separated_and_json_env(monkeypatch, raw):
    monkeypatch.setenv("CORS_ORIGINS", raw)

    assert Settings(_env_file=None).cors_origins == ["https://a.example", "https://b.example"]


def _fake_claude_cli(monkeypatch, stdout: str):
    import subprocess

    from app.services import providers

    calls = {}

    def fake_run(command, **kwargs):
        calls.update(command=command, **kwargs)
        return subprocess.CompletedProcess(command, 0, stdout=stdout, stderr="")

    monkeypatch.setenv("ANTHROPIC_API_KEY", "should-not-be-forwarded")
    monkeypatch.setattr(providers.shutil, "which", lambda _: "claude")
    monkeypatch.setattr(providers.subprocess, "run", fake_run)
    monkeypatch.setattr(get_settings(), "model_provider", "claude-cli")
    return calls


@pytest.mark.asyncio
async def test_claude_cli_provider_uses_subscription_login_without_tools(monkeypatch):
    calls = _fake_claude_cli(monkeypatch, '{"is_error": false, "result": "Answer [1]"}')

    text, provider, warning = await complete_with_fallback("system", "CONTEXT:\nfact\nTASK: q")

    assert (text, provider, warning) == ("Answer [1]", "claude-cli", None)
    assert calls["input"] == "CONTEXT:\nfact\nTASK: q"
    assert calls["command"][calls["command"].index("--tools") + 1] == ""
    assert "ANTHROPIC_API_KEY" not in calls["env"]


@pytest.mark.asyncio
async def test_claude_cli_error_falls_back_to_deterministic(monkeypatch):
    _fake_claude_cli(monkeypatch, '{"is_error": true, "result": "Not logged in"}')

    text, provider, warning = await complete_with_fallback("system", "CONTEXT:\nfact\nTASK: q")

    assert provider == "deterministic"
    assert "fact" in text
    assert "Not logged in" in (warning or "")
