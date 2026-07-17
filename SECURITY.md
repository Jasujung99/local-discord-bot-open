# Security

Never commit a Discord bot token. Store it only in `.env` or in a file outside the
repository referenced by `DISCORD_TOKEN_FILE`.

If a token appears in a commit, log, issue, screenshot, or pull request, reset it
immediately in the Discord Developer Portal. Removing the file from the latest commit
does not remove it from Git history.

Grant the bot only the permissions it needs: View Channel, Send Messages, Read Message
History, and optionally Add Reactions. Avoid Administrator permission.
