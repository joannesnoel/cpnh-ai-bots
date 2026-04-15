"""PDF extraction using the unstructured library.

Extracts text, tables, and figure captions from scientific PDFs.
"""

import logging
import re

from cpnh_assistant.extraction.chunker import ChunkResult, create_chunks, split_into_chunks

logger = logging.getLogger(__name__)


def extract_text_from_pdf(pdf_path: str) -> tuple[str, list[str]]:
    """Extract raw text and table content from a PDF using unstructured.

    Returns:
        Tuple of (full_text, table_texts)
    """
    from unstructured.partition.pdf import partition_pdf

    elements = partition_pdf(
        filename=pdf_path,
        strategy="auto",
        include_page_breaks=False,
    )

    text_parts: list[str] = []
    table_texts: list[str] = []

    for element in elements:
        element_type = type(element).__name__

        if element_type == "Table":
            table_text = str(element)
            if table_text.strip():
                table_texts.append(f"[Table]\n{table_text}")
        elif element_type in ("NarrativeText", "Title", "ListItem", "UncategorizedText"):
            text = str(element)
            if text.strip():
                text_parts.append(text)

    full_text = "\n\n".join(text_parts)
    return full_text, table_texts


def extract_figure_captions(text: str) -> list[str]:
    """Extract figure captions from text using regex patterns."""
    patterns = [
        r"((?:Figure|Fig\.?)\s+\d+[.:]\s*[^\n]+(?:\n(?![A-Z\d])[^\n]+)*)",
    ]
    captions: list[str] = []
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for match in matches:
            caption = match.strip()
            if len(caption) > 20:  # Filter out very short matches
                captions.append(f"[Figure Caption] {caption}")

    return captions


def extract_pdf(pdf_path: str) -> list[ChunkResult]:
    """Full PDF extraction pipeline.

    Extracts text, tables, and figure captions, then chunks everything.
    """
    logger.info("Extracting content from PDF: %s", pdf_path)

    full_text, table_texts = extract_text_from_pdf(pdf_path)
    figure_captions = extract_figure_captions(full_text)

    text_chunks = split_into_chunks(full_text)

    logger.info(
        "Extracted %d text chunks, %d tables, %d figure captions",
        len(text_chunks),
        len(table_texts),
        len(figure_captions),
    )

    return create_chunks(text_chunks, table_texts, figure_captions)
