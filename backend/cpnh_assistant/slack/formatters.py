"""Format RAG responses for Slack Block Kit."""

from langchain_core.documents import Document

MAX_TEXT_LENGTH = 2900  # Slack block limit is 3000, leave margin


def format_answer(answer: str, sources: list[Document]) -> list[dict]:
    """Format a RAG response as Slack Block Kit blocks."""
    blocks: list[dict] = []

    # Main answer
    answer_text = answer[:MAX_TEXT_LENGTH]
    if len(answer) > MAX_TEXT_LENGTH:
        answer_text += "..."

    blocks.append({
        "type": "section",
        "text": {"type": "mrkdwn", "text": answer_text},
    })

    # Sources — deduplicate by document name
    if sources:
        source_lines = []
        seen = set()
        for doc in sources:
            doc_name = doc.metadata.get("document_name", "Unknown")
            chunk_type = doc.metadata.get("chunk_type", "text")
            key = doc_name
            if key not in seen:
                seen.add(key)
                preview = doc.page_content[:80].replace("\n", " ")
                source_lines.append(f"- *{doc_name}* ({chunk_type}): _{preview}_...")

        if source_lines:
            blocks.append({"type": "divider"})
            sources_text = "*Sources:*\n" + "\n".join(source_lines[:5])
            blocks.append({
                "type": "context",
                "elements": [{"type": "mrkdwn", "text": sources_text[:MAX_TEXT_LENGTH]}],
            })

    return blocks


def format_error(message: str) -> list[dict]:
    """Format an error message for Slack."""
    return [
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f":warning: {message}"},
        }
    ]


def format_processing(message: str = "Looking into this...") -> list[dict]:
    """Format a processing indicator."""
    return [
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f":hourglass_flowing_sand: {message}"},
        }
    ]
