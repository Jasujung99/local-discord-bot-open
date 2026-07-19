import asyncio
from types import SimpleNamespace

import discord

from bot import (
    LocalDiscordBot,
    Settings,
    build_backend_payload,
    env_float,
    env_int,
    extract_backend_answer,
    is_wake_message,
    matches_target,
    split_message,
)


def message(*, bot_author=False, mentions=None, everyone=False, guild=None, channel=None):
    return SimpleNamespace(
        author=SimpleNamespace(bot=bot_author),
        mentions=list(mentions or []),
        mention_everyone=everyone,
        guild=guild,
        channel=channel,
    )


def test_direct_human_mention_wakes_bot():
    bot_user = object()
    incoming = message(mentions=[bot_user])
    assert is_wake_message(incoming, bot_user, allow_unmentioned=False, allow_everyone=False)


def test_unmentioned_human_is_ignored_by_default():
    assert not is_wake_message(message(), object(), allow_unmentioned=False, allow_everyone=False)


def test_everyone_is_ignored_by_default():
    assert not is_wake_message(message(everyone=True), object(), allow_unmentioned=False, allow_everyone=False)


def test_other_bot_requires_direct_mention_even_in_open_mode():
    assert not is_wake_message(message(bot_author=True), object(), allow_unmentioned=True, allow_everyone=True)


def test_target_accepts_ids():
    guild = SimpleNamespace(id=123, name="another-server")
    channel = SimpleNamespace(id=456, name="another-channel")
    assert matches_target(message(guild=guild, channel=channel), "123", "456")


def test_non_target_is_rejected():
    guild = SimpleNamespace(id=123, name="server")
    channel = SimpleNamespace(id=456, name="channel")
    assert not matches_target(message(guild=guild, channel=channel), "999", "456")


def test_long_message_is_split_below_limit():
    chunks = split_message("word " * 100, limit=100)
    assert len(chunks) > 1
    assert all(len(chunk) <= 100 for chunk in chunks)


def test_bot_blocks_all_output_mentions():
    bot = LocalDiscordBot(backend_settings("ollama"))
    try:
        assert bot.allowed_mentions.everyone is False
        assert bot.allowed_mentions.users is False
        assert bot.allowed_mentions.roles is False
        assert bot.allowed_mentions.replied_user is False
    finally:
        asyncio.run(bot.http.aclose())


def test_error_reply_failure_is_logged_without_escaping(caplog):
    bot = LocalDiscordBot(backend_settings("ollama"))

    class FailingMessage:
        async def reply(self, *_args, **_kwargs):
            response = SimpleNamespace(status=403, reason="Forbidden")
            raise discord.HTTPException(response, "denied")

    try:
        asyncio.run(bot.safe_error_reply(FailingMessage(), "error"))
        assert "Failed to send an error reply" in caplog.text
    finally:
        asyncio.run(bot.http.aclose())


def backend_settings(backend: str) -> Settings:
    return Settings(
        token="token",
        guild="guild",
        channel="channel",
        model="model",
        backend=backend,
        backend_url="http://localhost",
        backend_label="local",
        temperature=0.5,
        max_tokens=128,
        bot_name="bot",
        system_prompt="prompt",
        max_history=10,
        allow_unmentioned=False,
        allow_everyone=False,
    )


def test_ollama_payload_remains_supported():
    payload = build_backend_payload(backend_settings("ollama"), [{"role": "user", "content": "hi"}])
    assert payload["options"] == {"temperature": 0.5, "num_predict": 128}


def test_invalid_float_names_the_environment_variable(monkeypatch):
    monkeypatch.setenv("LLM_TEMPERATURE", "abc")
    try:
        env_float("LLM_TEMPERATURE", 0.7)
    except RuntimeError as exc:
        assert "LLM_TEMPERATURE" in str(exc)
    else:
        raise AssertionError("Expected invalid float setting to fail")


def test_invalid_integer_names_the_environment_variable(monkeypatch):
    monkeypatch.setenv("LLM_MAX_TOKENS", "abc")
    try:
        env_int("LLM_MAX_TOKENS", 768)
    except RuntimeError as exc:
        assert "LLM_MAX_TOKENS" in str(exc)
    else:
        raise AssertionError("Expected invalid integer setting to fail")


def test_openai_compatible_payload_and_response():
    payload = build_backend_payload(backend_settings("openai_compatible"), [{"role": "user", "content": "안녕"}])
    assert payload["max_tokens"] == 128
    data = {"choices": [{"message": {"content": "반가워요"}}]}
    assert extract_backend_answer(data, "openai_compatible") == "반가워요"
