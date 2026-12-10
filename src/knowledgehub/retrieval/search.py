import re
from collections import defaultdict

from rank_bm25 import BM25Okapi

from ..ingestion.indexer import embed_texts
from ..services.reliability import read_database
from .filters import build_filter


def tokenize(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def read_chunks(result):
    return [
        {"chunk_id": chunk_id, "text": text, "metadata": metadata}
        for chunk_id, text, metadata in zip(
            result["ids"], result["documents"], result["metadatas"]
        )
    ]


def get_dense_chunks(collection, question, where, limit, embed):
    vector = embed([question], task="RETRIEVAL_QUERY")[0]
    result = read_database(
        collection.query,
        query_embeddings=[vector], where=where, n_results=limit,
        include=["documents", "metadatas"],
    )
    first_query = {key: result[key][0] for key in ("ids", "documents", "metadatas")}
    return read_chunks(first_query)


def get_bm25_chunks(question, chunks, limit):
    words = tokenize(question)
    if not words or not chunks:
        return []
    corpus = [tokenize(chunk["text"]) for chunk in chunks]
    if not any(corpus):
        return []
    index = BM25Okapi(corpus)
    scores = index.get_scores(words)
    matches = [
        (score, chunk) for score, chunk, tokens in zip(scores, chunks, corpus)
        if set(words).intersection(tokens)
    ]
    matches.sort(key=lambda match: (-match[0], match[1]["chunk_id"]))
    return [chunk for _, chunk in matches[:limit]]


def reciprocal_rank_fusion(rankings, limit):
    """A chunk earns more points when it appears near the top of either list."""
    scores = defaultdict(float)
    chunks = {}
    for ranking in rankings:
        for rank, chunk in enumerate(ranking, start=1):
            chunk_id = chunk["chunk_id"]
            scores[chunk_id] += 1 / (60 + rank)
            chunks[chunk_id] = chunk
    ordered = sorted(scores, key=lambda chunk_id: (-scores[chunk_id], chunk_id))
    return [chunks[chunk_id] for chunk_id in ordered[:limit]]


def search_rankings(collection, question, source_types=None, top_k=8,
                    embed=embed_texts, method="hybrid", *, access_levels=None,
                    department=None, version=None, as_of=None, document_ids=None):
    where, can_search = build_filter(
        collection, source_types, access_levels, department, version, as_of, document_ids,
    )
    if not can_search:
        return {"dense": [], "bm25": [], "hybrid": []}
    chunks = read_chunks(read_database(collection.get, where=where, include=["documents", "metadatas"]))
    limit = min(top_k, len(chunks))
    dense = []
    lexical = []
    if limit and method in ("dense", "hybrid"):
        dense = get_dense_chunks(collection, question, where, limit, embed)
    if limit and method in ("bm25", "hybrid"):
        lexical = get_bm25_chunks(question, chunks, limit)
    return {
        "dense": dense,
        "bm25": lexical,
        "hybrid": reciprocal_rank_fusion([dense, lexical], limit),
    }
