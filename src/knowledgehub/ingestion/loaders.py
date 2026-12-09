from pathlib import Path

from docx import Document
from pypdf import PdfReader


def load_documents(path: Path):
    """Read one file and keep page numbers where the format provides them."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return [
            {"page": number, "text": page.extract_text() or ""}
            for number, page in enumerate(PdfReader(path).pages, start=1)
        ]
    if suffix == ".docx":
        text = "\n\n".join(paragraph.text for paragraph in Document(path).paragraphs)
        return [{"text": text}]
    if suffix in {".txt", ".md", ".markdown"}:
        return [{"text": path.read_text(encoding="utf-8")}]
    raise ValueError(f"Unsupported file format: {suffix}")


def normalise_documents(pages):
    """Clean spacing while keeping line breaks for chunking."""
    cleaned = []
    for page in pages:
        lines = [" ".join(line.split()) for line in page["text"].splitlines()]
        text = "\n".join(lines).strip()
        if text:
            cleaned.append({**page, "text": text})
    if not cleaned:
        raise ValueError("No readable text found")
    return cleaned
