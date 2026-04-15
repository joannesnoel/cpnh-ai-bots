"""HTML extraction using trafilatura and BeautifulSoup.

Extracts clean text from scientific article HTML pages.
"""

import logging

from cpnh_assistant.extraction.chunker import ChunkResult, create_chunks, split_into_chunks

logger = logging.getLogger(__name__)


def extract_text_from_html(html_content: str) -> str:
    """Extract main body text from HTML using trafilatura."""
    import trafilatura

    text = trafilatura.extract(
        html_content,
        include_tables=True,
        include_comments=False,
        favor_precision=True,
    )
    return text or ""


def extract_tables_from_html(html_content: str) -> list[str]:
    """Extract tables from HTML as text representations."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html_content, "html.parser")
    table_texts: list[str] = []

    for table in soup.find_all("table"):
        rows: list[str] = []
        for tr in table.find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
            if any(cells):
                rows.append(" | ".join(cells))
        if rows:
            table_texts.append(f"[Table]\n" + "\n".join(rows))

    return table_texts


def extract_html(html_content: str) -> list[ChunkResult]:
    """Full HTML extraction pipeline."""
    logger.info("Extracting content from HTML")

    full_text = extract_text_from_html(html_content)
    table_texts = extract_tables_from_html(html_content)

    text_chunks = split_into_chunks(full_text)

    logger.info(
        "Extracted %d text chunks, %d tables from HTML",
        len(text_chunks),
        len(table_texts),
    )

    return create_chunks(text_chunks, table_texts)
