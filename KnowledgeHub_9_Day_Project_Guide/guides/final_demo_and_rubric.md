# Submission, Final Demo and Rubric

## Submission
- Git repository with complete application and synthetic data.
- README with environment setup, ingestion, startup and test commands.
- Architecture and workflow diagrams.
- API examples and sample responses.
- ChromaDB rebuild/reopen instructions.
- Golden evaluation set and report.
- Unit/integration tests.
- Screenshots or short recording.
- Known limitations and future improvements.

## Final demonstration (10–12 minutes)
1. Show ingestion counts for policies, SOPs and historical cases.
2. Retrieve a chunk from ChromaDB with metadata.
3. Ask an answerable question and show citations.
4. Ask an unanswerable question and show abstention.
5. Compare dense, BM25, RRF and reranked results.
6. Demonstrate role-based metadata filtering.
7. Demonstrate a three-turn follow-up conversation and session isolation.
8. Run `CLM-1004`; show claim and coverage tool inputs/outputs.
9. Show deterministic estimate line items.
10. Show LangGraph nodes and structured preliminary report.
11. Pause for reviewer decision, resume and show audit timeline.
12. Discover/invoke MCP tools; show a retry/streaming event and evaluation report.

## Rubric (100)
| Area | Marks |
|---|---:|
| Ingestion, metadata, chunking and ChromaDB persistence | 12 |
| Grounded RAG, citations, hybrid search, RRF and reranking | 16 |
| Filters, conversation isolation and knowledge relationships | 10 |
| Validated deterministic tools and Gemini function calling | 12 |
| LangGraph state, nodes, routing and bounded execution | 14 |
| Human review, checkpoint/resume and audit | 10 |
| MCP integration and ADK comparison | 6 |
| Retry, timeout, fallback and streaming | 8 |
| Evaluation and automated tests | 8 |
| Documentation and demo quality | 4 |

A polished UI cannot compensate for fabricated claim facts, invalid citations, incorrect deterministic rules or missing human review.
