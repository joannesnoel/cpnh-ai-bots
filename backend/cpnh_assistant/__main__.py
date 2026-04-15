import asyncio
import logging
import threading

import uvicorn

from cpnh_assistant.config import settings

# Pre-import langchain_core in the main thread so that its pydantic.v1 lazy
# loader runs before any background thread tries to import it (thread-unsafe).
import langchain_core.documents  # noqa: F401

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def start_slack_bot() -> None:
    from cpnh_assistant.slack.bot import start_bot

    try:
        start_bot()
    except Exception:
        logger.exception("Slack bot failed to start")


def main() -> None:
    settings.pdf_dir.mkdir(parents=True, exist_ok=True)

    # Start Slack bot in background thread if configured
    if settings.slack_bot_token and settings.slack_app_token:
        slack_thread = threading.Thread(target=start_slack_bot, daemon=True)
        slack_thread.start()
        logger.info("Slack bot started in background thread")
    else:
        logger.warning("Slack tokens not configured, skipping Slack bot")

    # Start FastAPI
    from cpnh_assistant.api.app import create_app

    app = create_app()
    uvicorn.run(app, host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
