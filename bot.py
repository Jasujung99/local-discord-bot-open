from __future__ import annotations

import asyncio
import logging
import os
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import discord
import httpx
from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("local-ollama-discord")


def env_bool(name: str, default: bool = False) -> bool:
    fallback = "true" if default else "false"
    return os.getenv(name, fallback).strip().lower() in {"1", "true", "yes", "on"}


def ollama_health_url(chat_url: str) -> str:
    base = chat_url.split("/api/", 1)[0].rstrip("/")
    return f"{base}/api/tags"


def split_message(text: str, limit: int = 1900) -> list[str]:
    text = text.strip()
    if not text:
        return ["The model returned an empty response."]

    chunks: list[str] = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = text.rfind(" ", 0, limit)
        if cut < limit // 2:
            cut = limit
        chunks.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        chunks.append(text)
    return chunks


def is_wake_message(
    message: Any,
    bot_user: object,
    *,
    allow_unmentioned: bool,
    allow_everyone: bool,
) -> bool:
    directly_mentioned = bot_user in message.mentions
    if message.author.bot:
        return directly_mentioned
    if allow_unmentioned:
        return True
    return directly_mentioned or (allow_everyone and message.mention_everyone)


def matches_target(message: Any, guild_target: str, channel_target: str) -> bool:
    if message.guild is None:
        return False
    guild_ok = str(message.guild.id) == guild_target or message.guild.name == guild_target
    channel_name = getattr(message.channel, "name", "")
    channel_ok = str(message.channel.id) == channel_target or channel_name == channel_target
    return guild_ok and channel_ok


@dataclass(frozen=True)
class Settings:
    token: str
    guild: str
    channel: str
    model: str
    ollama_url: str
    bot_name: str
    system_prompt: str
    max_history: int
    allow_unmentioned: bool
    allow_everyone: bool

    @classmethod
    def from_environment(cls) -> Settings:
        project_dir = Path(__file__).resolve().parent
        load_dotenv(project_dir / ".env")

        token = os.getenv("DISCORD_BOT_TOKEN", "").strip()
        token_file = os.getenv("DISCORD_TOKEN_FILE", "").strip()
        if not token and token_file:
            token = Path(token_file).expanduser().read_text(encoding="utf-8-sig").strip()

        guild = os.getenv("DISCORD_GUILD", "").strip()
        channel = os.getenv("DISCORD_CHANNEL", "").strip()
        missing = [
            name
            for name, value in {
                "DISCORD_BOT_TOKEN": token,
                "DISCORD_GUILD": guild,
                "DISCORD_CHANNEL": channel,
            }.items()
            if not value
        ]
        if missing:
            raise RuntimeError(f"Missing required settings: {', '.join(missing)}")

        model = os.getenv("OLLAMA_MODEL", "gemma3:4b").strip()
        bot_name = os.getenv("BOT_NAME", "Local Ollama Bot").strip()
        system_prompt = os.getenv(
            "SYSTEM_PROMPT",
            (
                f"You are {bot_name}, a local AI participant in a Discord channel. "
                f"You run through Ollama using {model}. Be concise, answer in the "
                "speaker's language, and never claim to be a cloud-hosted model."
            ),
        )
        return cls(
            token=token,
            guild=guild,
            channel=channel,
            model=model,
            ollama_url=os.getenv(
                "OLLAMA_URL", "http://127.0.0.1:11434/api/chat"
            ).strip(),
            bot_name=bot_name,
            system_prompt=system_prompt,
            max_history=int(os.getenv("MAX_HISTORY", "10")),
            allow_unmentioned=env_bool("ALLOW_UNMENTIONED"),
            allow_everyone=env_bool("ALLOW_EVERYONE_MENTION"),
        )


class OllamaDiscordBot(discord.Client):
    def __init__(self, settings: Settings) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.settings = settings
        self.history: dict[int, deque[dict[str, str]]] = defaultdict(
            lambda: deque(maxlen=settings.max_history)
        )
        self.request_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
        self.http = httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=10.0))

    async def close(self) -> None:
        await self.http.aclose()
        await super().close()

    def clean_prompt(self, message: discord.Message) -> str:
        content = message.content
        if self.user is not None:
            content = content.replace(f"<@{self.user.id}>", "")
            content = content.replace(f"<@!{self.user.id}>", "")
        return content.strip()

    async def ask_ollama(self, channel_id: int, prompt: str, author: str) -> str:
        conversation = list(self.history[channel_id])
        user_content = f"{author}: {prompt}"
        payload = {
            "model": self.settings.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": self.settings.system_prompt},
                *conversation,
                {"role": "user", "content": user_content},
            ],
            "options": {"temperature": 0.7},
        }
        response = await self.http.post(self.settings.ollama_url, json=payload)
        response.raise_for_status()
        data = response.json()
        answer = str(data.get("message", {}).get("content", "")).strip()
        self.history[channel_id].append({"role": "user", "content": user_content})
        self.history[channel_id].append({"role": "assistant", "content": answer})
        return answer

    async def ollama_is_online(self) -> bool:
        try:
            response = await self.http.get(
                ollama_health_url(self.settings.ollama_url), timeout=3.0
            )
            response.raise_for_status()
            return True
        except httpx.HTTPError:
            return False

    async def on_ready(self) -> None:
        assert self.user is not None
        log.info("Logged in as %s (%s), model=%s", self.user, self.user.id, self.settings.model)
        visible = any(
            (guild.name == self.settings.guild or str(guild.id) == self.settings.guild)
            and (channel.name == self.settings.channel or str(channel.id) == self.settings.channel)
            for guild in self.guilds
            for channel in guild.text_channels
        )
        if visible:
            log.info("Target channel is visible and ready")
        else:
            log.warning("Target channel is not visible; check the invite and channel permissions")

    async def on_disconnect(self) -> None:
        log.warning("Discord gateway disconnected; waiting for automatic reconnect")

    async def on_resumed(self) -> None:
        log.info("Discord gateway session resumed")

    async def on_message(self, message: discord.Message) -> None:
        if self.user is None or message.author.id == self.user.id:
            return
        if not matches_target(message, self.settings.guild, self.settings.channel):
            return
        if not is_wake_message(
            message,
            self.user,
            allow_unmentioned=self.settings.allow_unmentioned,
            allow_everyone=self.settings.allow_everyone,
        ):
            return

        prompt = self.clean_prompt(message) or "Briefly introduce yourself and your local model."
        if prompt.lower() in {"status", "!status", "상태"}:
            mode = "all messages" if self.settings.allow_unmentioned else "mention-only"
            ollama_state = "online" if await self.ollama_is_online() else "offline"
            await message.reply(
                f"{self.settings.bot_name} Discord online · "
                f"Ollama {ollama_state} · model `{self.settings.model}` · {mode}",
                mention_author=False,
            )
            return

        async with self.request_locks[message.channel.id]:
            try:
                async with message.channel.typing():
                    answer = await self.ask_ollama(
                        message.channel.id,
                        prompt,
                        message.author.display_name,
                    )
                for index, chunk in enumerate(split_message(answer)):
                    if index == 0:
                        await message.reply(chunk, mention_author=False)
                    else:
                        await message.channel.send(chunk)
            except httpx.HTTPError:
                log.exception("Ollama request failed")
                await message.reply(
                    "The local AI server is unavailable. Start Ollama and try again.",
                    mention_author=False,
                )
            except Exception:
                log.exception("Unhandled message error")
                await message.reply(
                    "An unexpected error occurred. Check the local logs.",
                    mention_author=False,
                )


async def main() -> None:
    settings = Settings.from_environment()
    bot = OllamaDiscordBot(settings)
    await bot.start(settings.token, reconnect=True)


if __name__ == "__main__":
    asyncio.run(main())
