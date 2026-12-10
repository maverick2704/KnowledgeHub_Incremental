from typing import Literal

from fastapi import FastAPI, HTTPException
from google.genai.errors import APIError
from pydantic import BaseModel, Field, field_validator

from ..ingestion.indexer import DATABASE, open_collection
from ..rag.answers import ask_question


app = FastAPI(title="KnowledgeHub")


class KnowledgeQuery(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    source_types: list[Literal["policy", "sop", "historical_claim"]] | None = None
    top_k: int = Field(default=8, ge=1, le=20)
    session_id: str | None = None  # Accepted for the API contract. No history is stored.
    retrieval_method: Literal["dense", "bm25", "hybrid"] = "hybrid"

    @field_validator("question", mode="before")
    @classmethod
    def strip_question(cls, value):
        return value.strip() if isinstance(value, str) else value


@app.post("/knowledge/query")
def query_knowledge(request: KnowledgeQuery):
    if not (DATABASE / "chroma.sqlite3").is_file():
        raise HTTPException(503, "Run Day 32 ingestion to create the knowledge base.")
    collection = open_collection()
    if not collection.count():
        raise HTTPException(503, "The knowledge base is empty. Run Day 32 ingestion.")
    try:
        return ask_question(collection, request.question, request.source_types,
                            request.top_k, request.retrieval_method)
    except APIError as error:
        raise HTTPException(502, f"Gemini request failed (status {error.code}).") from error
    except ValueError as error:
        raise HTTPException(503, "Check the Gemini key and answer model settings.") from error
