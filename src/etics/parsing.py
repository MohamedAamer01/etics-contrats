"""Parsing : extraction du texte d'un contrat (PDF, DOCX, TXT), page par page."""
from pathlib import Path

SUPPORTED = {".pdf", ".docx", ".txt", ".md"}


def extract_pages(path: str | Path) -> list[str]:
    """Retourne la liste des pages (texte brut). Un DOCX/TXT = une seule « page »."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        return [(p.extract_text() or "") for p in reader.pages]
    if ext == ".docx":
        import docx
        d = docx.Document(str(path))
        return ["\n".join(p.text for p in d.paragraphs)]
    if ext in {".txt", ".md"}:
        # Convention : un saut de page = ligne contenant uniquement "\f" ou "---page---"
        text = path.read_text(encoding="utf-8")
        parts = text.replace("---page---", "\f").split("\f")
        return [p for p in parts if p.strip()]
    raise ValueError(f"Format non supporté : {ext}")


def list_documents(folder: str | Path) -> list[Path]:
    folder = Path(folder)
    if folder.is_file():
        return [folder]
    return sorted(p for p in folder.rglob("*") if p.suffix.lower() in SUPPORTED)


def guess_language(text: str) -> str:
    """Heuristique simple fr / en / ar."""
    if sum("؀" <= ch <= "ۿ" for ch in text[:2000]) > 50:
        return "ar"
    sample = f" {text[:3000].lower()} "
    fr = sum(sample.count(w) for w in (" le ", " la ", " les ", " des ", " du "))
    en = sum(sample.count(w) for w in (" the ", " and ", " of ", " shall "))
    return "en" if en > fr else "fr"
