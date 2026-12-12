"""Découpage d'un contrat en clauses.

Résout le problème « Context Window Exceeded » : au lieu d'envoyer 20 pages au LLM,
on envoie une clause (ou un petit groupe de paragraphes) à la fois.
"""
import re
from dataclasses import dataclass

from .config import MAX_CHUNK_CHARS

# "Article 12", "ARTICLE 3 -", "Art. 4", "Article premier", "12.", "12.3 "
ARTICLE_RE = re.compile(
    r"^\s*(?:(?:article|art\.)\s+(?:\d+(?:\.\d+)*|premier|1er)\b|\d+(?:\.\d+)*[.)-]?\s+[A-ZÉÈÀ])",
    re.IGNORECASE | re.MULTILINE,
)


@dataclass
class Chunk:
    clause_ref: str
    page_number: int
    text: str


def _split_long(text: str, max_chars: int) -> list[str]:
    """Coupe un texte trop long sur les fins de paragraphe ou de phrase."""
    if len(text) <= max_chars:
        return [text]
    pieces, current = [], ""
    for para in re.split(r"(?<=[.;:])\s+|\n{2,}", text):
        if len(current) + len(para) + 1 > max_chars and current:
            pieces.append(current.strip())
            current = ""
        current += para + " "
    if current.strip():
        pieces.append(current.strip())
    return pieces


def chunk_pages(pages: list[str], max_chars: int = MAX_CHUNK_CHARS) -> list[Chunk]:
    """Découpe par article ; à défaut, par paragraphes de taille bornée."""
    chunks: list[Chunk] = []
    for page_no, page in enumerate(pages, start=1):
        starts = [m.start() for m in ARTICLE_RE.finditer(page)]
        if not starts:
            segments = [("", page)]
        else:
            segments = []
            if starts[0] > 0 and page[: starts[0]].strip():
                segments.append(("", page[: starts[0]]))
            for i, s in enumerate(starts):
                end = starts[i + 1] if i + 1 < len(starts) else len(page)
                seg = page[s:end]
                ref = seg.strip().splitlines()[0][:60]
                segments.append((ref, seg))
        for ref, seg in segments:
            for j, piece in enumerate(_split_long(seg.strip(), max_chars)):
                if len(piece) < 20:  # ignore les bribes (numéros de page...)
                    continue
                label = ref or f"Page {page_no}"
                if j:
                    label += f" (suite {j})"
                chunks.append(Chunk(label, page_no, piece))
    return chunks
