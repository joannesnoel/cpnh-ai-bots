"""Slack event handlers for the research assistant bot."""

import logging
import re

from cpnh_assistant.models.database import make_session_factory
from cpnh_assistant.rag.chain import ask_question
from cpnh_assistant.slack.formatters import format_answer, format_error, format_processing

logger = logging.getLogger(__name__)

# Slack bot gets its own session factory (its own engine + connection pool)
# because it runs in a separate event loop from FastAPI.
_slack_session_factory = None


def _get_slack_session_factory():
    global _slack_session_factory
    if _slack_session_factory is None:
        _slack_session_factory = make_session_factory()
    return _slack_session_factory


def _extract_question(text: str, bot_user_id: str | None = None) -> str:
    """Remove bot mention from the message text to get the question."""
    if bot_user_id:
        text = re.sub(rf"<@{bot_user_id}>", "", text)
    return text.strip()


async def _fetch_thread_history(
    client, channel: str, thread_ts: str, bot_user_id: str, current_ts: str,
) -> list[dict[str, str]]:
    """Fetch prior messages in a Slack thread and return as OpenAI message dicts."""
    result = await client.conversations_replies(
        channel=channel, ts=thread_ts, limit=50,
    )
    messages = result.get("messages", [])

    history: list[dict[str, str]] = []
    for msg in messages:
        # Skip the current message (we send it separately) and bot "thinking" placeholders
        if msg.get("ts") == current_ts:
            continue
        text = (msg.get("text") or "").strip()
        if not text:
            continue

        if msg.get("bot_id") or msg.get("user") == bot_user_id:
            history.append({"role": "assistant", "content": text})
        else:
            cleaned = _extract_question(text, bot_user_id)
            if cleaned:
                history.append({"role": "user", "content": cleaned})

    return history


async def handle_mention(event: dict, say, client) -> None:
    """Handle when the bot is mentioned in a channel."""
    text = event.get("text", "")
    thread_ts = event.get("thread_ts") or event.get("ts")

    # Get bot user ID
    auth = await client.auth_test()
    bot_user_id = auth["user_id"]

    question = _extract_question(text, bot_user_id)
    if not question:
        await say(
            text="Please ask me a question! For example: _What are the key findings on X?_",
            thread_ts=thread_ts,
        )
        return

    # Post a thinking indicator
    thinking = await say(
        text="Looking into this...",
        blocks=format_processing(),
        thread_ts=thread_ts,
    )

    try:
        history = await _fetch_thread_history(
            client, event["channel"], thread_ts, bot_user_id, event["ts"],
        )

        response = await ask_question(
            question,
            session_factory=_get_slack_session_factory(),
            conversation_history=history,
        )

        await client.chat_update(
            channel=event["channel"],
            ts=thinking["ts"],
            text=response.answer,
            blocks=format_answer(response.answer, response.sources),
        )
    except Exception as e:
        logger.exception("Error processing question")
        await client.chat_update(
            channel=event["channel"],
            ts=thinking["ts"],
            text=f"Error: {e}",
            blocks=format_error(f"Sorry, I encountered an error: {e}"),
        )


async def handle_dm(event: dict, say, client) -> None:
    """Handle direct messages to the bot."""
    # Ignore bot's own messages
    if event.get("bot_id"):
        return

    text = event.get("text", "").strip()
    thread_ts = event.get("thread_ts") or event.get("ts")

    if not text:
        return

    # Get bot user ID for history parsing
    auth = await client.auth_test()
    bot_user_id = auth["user_id"]

    thinking = await say(
        text="Looking into this...",
        blocks=format_processing(),
        thread_ts=thread_ts,
    )

    try:
        history = await _fetch_thread_history(
            client, event["channel"], thread_ts, bot_user_id, event["ts"],
        )

        response = await ask_question(
            text,
            session_factory=_get_slack_session_factory(),
            conversation_history=history,
        )

        await client.chat_update(
            channel=event["channel"],
            ts=thinking["ts"],
            text=response.answer,
            blocks=format_answer(response.answer, response.sources),
        )
    except Exception as e:
        logger.exception("Error processing DM question")
        await client.chat_update(
            channel=event["channel"],
            ts=thinking["ts"],
            text=f"Error: {e}",
            blocks=format_error(f"Sorry, I encountered an error: {e}"),
        )
