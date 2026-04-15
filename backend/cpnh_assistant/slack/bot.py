"""Slack Bolt app with Socket Mode."""

import logging

from slack_bolt.adapter.socket_mode import SocketModeHandler
from slack_bolt.app.async_app import AsyncApp

from cpnh_assistant.config import settings
from cpnh_assistant.slack.handlers import handle_dm, handle_mention

logger = logging.getLogger(__name__)


def create_slack_app() -> AsyncApp:
    """Create and configure the Slack Bolt async app."""
    app = AsyncApp(token=settings.slack_bot_token)

    @app.event("app_mention")
    async def on_mention(event, say, client):
        await handle_mention(event, say, client)

    @app.event("message")
    async def on_message(event, say, client):
        # Only handle DMs (im channel type)
        if event.get("channel_type") == "im":
            await handle_dm(event, say, client)

    return app


def start_bot() -> None:
    """Start the Slack bot in Socket Mode (blocking)."""
    logger.info("Starting Slack bot in Socket Mode...")
    app = create_slack_app()

    from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler

    import asyncio

    async def _run():
        handler = AsyncSocketModeHandler(app, settings.slack_app_token)
        await handler.start_async()

    asyncio.run(_run())
