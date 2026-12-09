# Folder-by-folder guide

| Path | Responsibility |
|---|---|
| `src/config/` | Environment settings, model IDs, Chroma path |
| `src/ingestion/loaders.py` | PDF/DOCX/TXT loading |
| `src/ingestion/metadata.py` | Metadata extraction and validation |
| `src/ingestion/chunking.py` | Recursive and selected chunking strategy |
| `src/ingestion/indexer.py` | Embeddings, Chroma collection, deterministic IDs and re-ingestion |
| `src/retrieval/dense.py` | Chroma vector search |
| `src/retrieval/lexical.py` | BM25 index/search |
| `src/retrieval/fusion.py` | RRF |
| `src/retrieval/reranker.py` | Cross-encoder |
| `src/retrieval/filters.py` | Role and metadata filters |
| `src/rag/` | Grounded prompt and RAG chain |
| `src/tools/claims.py` | Claim lookup |
| `src/tools/policy.py` | Deterministic coverage rules |
| `src/tools/estimates.py` | Fixed-rate repair calculator |
| `src/agents/` | Gemini tool-calling adapter and specialist prompts |
| `src/workflows/` | Typed LangGraph state, nodes, edges and checkpointing |
| `src/memory/` | Session context and isolation |
| `src/mcp/` | MCP server and client |
| `src/services/` | Shared business/application services |
| `src/api/` | FastAPI routes and schemas |
| `src/observability/` | Structured logs, trace IDs and progress events |
| `tests/unit/` | Isolated function tests |
| `tests/integration/` | Chroma, API, graph and MCP tests |
| `tests/evaluation/` | Golden questions and scorecards |

Do not put all logic in `main.py`. LangGraph and MCP must reuse the same underlying service functions, not maintain duplicate implementations.
