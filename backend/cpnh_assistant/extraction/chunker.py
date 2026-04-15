"""Text chunking logic inspired by SciDaEx's approach.

Splits text into chunks respecting section boundaries, with configurable
size targets. Excludes reference sections by default.
"""

from dataclasses import dataclass


@dataclass
class ChunkResult:
    content: str
    chunk_type: str = "text"
    page_number: int | None = None


REFERENCE_HEADERS = {
    "references",
    "bibliography",
    "works cited",
    "literature cited",
    "citations",
}


def _is_reference_section(text: str) -> bool:
    first_line = text.strip().split("\n")[0].strip().lower().rstrip(".:;")
    return first_line in REFERENCE_HEADERS


def split_into_chunks(
    text: str,
    *,
    max_chunk_size: int = 4000,
    target_size: int = 3800,
    min_combine_size: int = 2000,
    exclude_references: bool = True,
) -> list[str]:
    """Split text into chunks respecting paragraph/section boundaries.

    Args:
        text: The full text to split.
        max_chunk_size: Hard maximum characters per chunk.
        target_size: Target chunk size — tries to stay near this.
        min_combine_size: Chunks smaller than this are merged with the next.
        exclude_references: If True, drop the references section.
    """
    # Split by double newlines (paragraph boundaries)
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

    if exclude_references:
        filtered = []
        for p in paragraphs:
            if _is_reference_section(p):
                break
            filtered.append(p)
        paragraphs = filtered

    if not paragraphs:
        return []

    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        # If adding this paragraph would exceed max, flush current
        if current and len(current) + len(para) + 2 > max_chunk_size:
            chunks.append(current.strip())
            current = para
        else:
            current = f"{current}\n\n{para}" if current else para

    if current.strip():
        chunks.append(current.strip())

    # Merge small trailing chunks
    merged: list[str] = []
    for chunk in chunks:
        if merged and len(merged[-1]) < min_combine_size and len(merged[-1]) + len(chunk) + 2 <= max_chunk_size:
            merged[-1] = f"{merged[-1]}\n\n{chunk}"
        else:
            merged.append(chunk)

    return merged


def create_chunks(
    text_chunks: list[str],
    table_texts: list[str] | None = None,
    figure_texts: list[str] | None = None,
) -> list[ChunkResult]:
    """Combine text, table, and figure chunks into a unified list."""
    results: list[ChunkResult] = []

    for chunk in text_chunks:
        results.append(ChunkResult(content=chunk, chunk_type="text"))

    for table in table_texts or []:
        results.append(ChunkResult(content=table, chunk_type="table"))

    for figure in figure_texts or []:
        results.append(ChunkResult(content=figure, chunk_type="figure"))

    return results
