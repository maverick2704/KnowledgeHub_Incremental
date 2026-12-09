import json
import os
from collections import Counter
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from google import genai
from google.genai import types

from .chunking import chunk_documents
from .loaders import load_documents, normalise_documents
from .metadata import validate_metadata


ROOT = Path(__file__).resolve().parents[3]
DATA_PACK = ROOT / "KnowledgeHub_Synthetic_Data_Pack"
DATABASE = ROOT / "storage" / "chroma_db"
COLLECTION = "knowledgehub_claims"
MODEL = "gemini-embedding-001"


def embed_texts(texts, task="RETRIEVAL_DOCUMENT"):
    load_dotenv(ROOT / ".env")
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("Add your Gemini API key to GEMINI_API_KEY in .env")
    with genai.Client(api_key=api_key) as client:
        response = client.models.embed_content(
            model=MODEL,
            contents=texts,
            config=types.EmbedContentConfig(task_type=task),
        )
    return [embedding.values for embedding in response.embeddings]


def open_collection(database=DATABASE):
    client = chromadb.PersistentClient(path=str(database))
    return client.get_or_create_collection(
        name=COLLECTION,
        embedding_function=None,
        configuration={"hnsw": {"space": "cosine"}},
    )


def index_documents(collection, chunks, embed=embed_texts):
    """Index one document. Skip identical chunks and remove obsolete chunk IDs."""
    document_id = chunks[0]["metadata"]["document_id"]
    old = collection.get(where={"document_id": document_id})
    existing = {
        chunk_id: (text, metadata)
        for chunk_id, text, metadata in zip(old["ids"], old["documents"], old["metadatas"])
    }
    changed = [
        chunk for chunk in chunks
        if existing.get(chunk["id"]) != (chunk["text"], chunk["metadata"])
    ]
    if changed:
        texts = [chunk["text"] for chunk in changed]
        collection.upsert(
            ids=[chunk["id"] for chunk in changed],
            documents=texts,
            metadatas=[chunk["metadata"] for chunk in changed],
            embeddings=embed(texts),
        )
    obsolete = existing.keys() - {chunk["id"] for chunk in chunks}
    if obsolete:
        collection.delete(ids=sorted(obsolete))
    return bool(changed or obsolete)


def get_ingestion_report(collection=None, errors=None, skipped=None):
    metadata = collection.get(include=["metadatas"])["metadatas"] if collection is not None else []
    documents = {row["document_id"]: row["source_type"] for row in metadata}
    return {
        "documents": len(documents),
        "documents_by_source": dict(Counter(documents.values())),
        "chunks": len(metadata),
        "chunks_by_source": dict(Counter(row["source_type"] for row in metadata)),
        "skipped": skipped or [],
        "errors": errors or [],
    }


def ingest_all(document_id=None, data_pack=DATA_PACK, database=DATABASE, embed=embed_texts):
    metadata_file = data_pack / "metadata" / "document_metadata.json"
    records = json.loads(metadata_file.read_text(encoding="utf-8"))
    collection = None
    errors = []
    skipped = []
    for record in records:
        if document_id is not None and document_id != record.get("document_id"):
            continue
        filename = record.get("file_pdf") or record.get("document_id", "unknown")
        try:
            metadata = validate_metadata(record)
            pages = normalise_documents(load_documents(data_pack / record["file_pdf"]))
            chunks = chunk_documents(pages, metadata)
            if collection is None:
                collection = open_collection(database)
            if not index_documents(collection, chunks, embed):
                skipped.append({"file": filename, "reason": "Already indexed"})
        except Exception as error:
            errors.append({"file": filename, "reason": str(error)})
    if document_id is not None and not any(record.get("document_id") == document_id for record in records):
        errors.append({"file": document_id, "reason": "Document ID not found"})
    if collection is None and (database / "chroma.sqlite3").is_file():
        collection = open_collection(database)
    return get_ingestion_report(collection, errors, skipped)


def reindex_document(document_id):
    return ingest_all(document_id=document_id)


def get_demo_chunks(collection):
    for document_id in ("POL-001", "SOP-001", "HIST-001"):
        chunk_id = f"{document_id}-chunk-0"
        result = collection.get(ids=[chunk_id])
        if not result["ids"]:
            raise ValueError(f"{chunk_id} is missing. Run ingestion first.")
        yield {"id": chunk_id, "text": result["documents"][0], "metadata": result["metadatas"][0]}
