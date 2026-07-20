from types import SimpleNamespace

from bot import is_wake_message, matches_target, ollama_health_url, split_message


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
    assert is_wake_message(
        incoming, bot_user, allow_unmentioned=False, allow_everyone=False
    )


def test_unmentioned_human_is_ignored_by_default():
    assert not is_wake_message(
        message(), object(), allow_unmentioned=False, allow_everyone=False
    )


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


def test_ollama_health_url_uses_same_server():
    assert (
        ollama_health_url("http://127.0.0.1:11434/api/chat")
        == "http://127.0.0.1:11434/api/tags"
    )
