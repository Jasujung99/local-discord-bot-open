# Local Ollama Discord Bot

A small, self-hosted bridge that lets a Discord bot answer with any model served by
[Ollama](https://ollama.com/). Messages stay on the machine running the bot except for
the Discord message transport itself.

## What it does

- listens only in one configured Discord server and channel
- responds to direct mentions by default
- prevents bot-to-bot loops by requiring other bots to mention it directly
- keeps a short in-memory conversation history per channel
- exposes a fast `status` command that distinguishes Discord and Ollama connectivity
- supports Windows logon autostart without embedding secrets in the task definition

## Requirements

- Python 3.11 or newer
- Ollama running locally with a downloaded model
- a Discord application with a bot user
- Message Content Intent enabled in the Discord Developer Portal

The bot normally needs only View Channel, Send Messages, and Read Message History in
the target channel. Do not grant Administrator permission.

## Windows quick start

```powershell
git clone https://github.com/Jasujung99/local-discord-bot-open.git
cd local-discord-bot-open
.\setup.ps1
```

Edit the generated `.env` file and set:

```dotenv
DISCORD_BOT_TOKEN=your-token
DISCORD_GUILD=your-server-id
DISCORD_CHANNEL=your-channel-id
OLLAMA_MODEL=gemma3:4b
```

Then start the bot:

```powershell
.\start-bot.ps1
```

Mention the bot followed by `status` to check Discord and Ollama connectivity without
running model inference. A normal prompt calls Ollama at
`http://127.0.0.1:11434/api/chat`.

## Other platforms

Create a virtual environment, install `requirements.txt`, copy `.env.example` to
`.env`, and run:

```bash
python bot.py
```

## Windows autostart

After setup and a successful manual run:

```powershell
.\install-autostart.ps1
```

This creates a per-user scheduled task named `Local Ollama Discord Bot` that runs at
Windows logon. The launcher supervises the Python process with exponential backoff, and
a second watchdog task checks every two minutes and restores the service if the main
supervisor disappears. Runtime logs rotate after 5MB. Remove both tasks with:

```powershell
.\uninstall-autostart.ps1
```

Ollama must also be running for model responses. The Discord bot can connect and answer
`status` while Ollama is offline, but inference requests will fail cleanly.

## Configuration

All settings are environment variables documented in `.env.example`. IDs are preferred
for `DISCORD_GUILD` and `DISCORD_CHANNEL` because names can change.

`ALLOW_UNMENTIONED=false` is the safe default. Even when enabled, messages from other
bots still require a direct mention to prevent feedback loops. Human `@everyone`
messages are ignored unless `ALLOW_EVERYONE_MENTION=true` is explicitly set.

## Tests and CI

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -q
```

GitHub Actions runs syntax checks, linting, and unit tests on Python 3.11–3.13. It does
not need a Discord token or an Ollama server because the tests cover routing, wake-up,
loop prevention, and message splitting as pure local logic.

## Security

`.env`, `token.txt`, logs, caches, and virtual environments are ignored by Git. Before
every public push, inspect `git status` and the staged diff. If a Discord token ever
enters Git history, reset the token in the Discord Developer Portal immediately.

## License

MIT
