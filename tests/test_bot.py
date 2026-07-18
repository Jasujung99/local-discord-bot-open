from types import SimpleNamespace

from bot import (
    Settings,
    build_backend_payload,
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
    assert not is_wake_message(
        message(everyone=True), object(), allow_unmentioned=False, allow_everyone=False
    )


def test_other_bot_requires_direct_mention_even_in_open_mode():
    assert not is_wake_message(
        message(bot_author=True), object(), allow_unmentioned=True, allow_everyone=True
    )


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


def backend_settings(backend: str) -> Settings:
    return Settings(
        "token",
        "guild",
        "channel",
        "model",
        backend,
        "http://localhost",
        "local",
        0.5,
        128,
        "bot",
        "prompt",
        10,
        False,
        False,
    )


def test_ollama_payload_remains_supported():
    payload = build_backend_payload(backend_settings("ollama"), [{"role": "user", "content": "hi"}])
    assert payload["options"] == {"temperature": 0.5}


def test_openai_compatible_payload_and_response():
    payload = build_backend_payload(
        backend_settings("openai_compatible"), [{"role": "user", "content": "안녕"}]
    )
    assert payload["max_tokens"] == 128
    data = {"choices": [{"message": {"content": "반가워요"}}]}
    assert extract_backend_answer(data, "openai_compatible") == "반가워요"
