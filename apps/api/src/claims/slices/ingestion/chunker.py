"""Split a document page by page. A chunk never crosses a page, so every citation points to one exact page."""
import base64
import hashlib
from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    id: str
    doc_id: str
    page: int
    text: str


def _id(doc_id: str, page: int, n: int) -> str:
    # Azure AI Search keys allow letters, digits, '-', '_' and '='; urlsafe base64 of a hash fits.
    return base64.urlsafe_b64encode(hashlib.sha256(f"{doc_id}|{page}|{n}".encode()).digest()[:18]).decode()


def chunk_pages(doc_id: str, pages: list[str], max_chars: int = 1200, overlap: int = 150) -> list[Chunk]:
    assert 0 <= overlap < max_chars
    out = []
    for page, raw in enumerate(pages, start=1):
        text = " ".join(raw.split())
        start, n = 0, 0
        while start < len(text):
            end = min(start + max_chars, len(text))
            space = text.rfind(" ", start + 1, end)
            if end < len(text) and space > start:  # break on a space so words stay whole
                end = space
            out.append(Chunk(_id(doc_id, page, n), doc_id, page, text[start:end].strip()))
            if end >= len(text):
                break
            start, n = max(end - overlap, start + 1), n + 1
    return out
