# Day 32 — Document Ingestion and ChromaDB Knowledge Base

**Business objective:** Northstar's claims team has policy wording, operating procedures and historical case summaries in separate folders. Build a repeatable ingestion service so these sources can be searched together while preserving provenance.

## Tasks
1. Create the synthetic corpus: 6 policy documents, 5 SOPs and 8 historical claim summaries. Use the exact topics and fields in the project README. Include similar clauses with different conditions to test retrieval.
2. Implement loaders for the file formats selected (PDF, DOCX, TXT/Markdown). Implement text normalisation and report empty/unreadable files.
3. Attach and validate `document_id`, `source_type`, `title`, `effective_date`, `version`, `department`, `access_level`; retain page/section if available. Reject missing required metadata rather than inventing dates.
4. For two policy documents, compare recursive chunking at two sizes (e.g. 500 and 900 characters) with fixed overlap. In a notebook, also implement a small semantic chunking experiment using sentence embeddings and a documented boundary threshold. Inspect three chunk examples and select one final strategy.
5. Embed final chunks with one compatible Gemini embedding model. Persist text, embeddings and metadata in ChromaDB collection `knowledgehub_claims`. Use deterministic IDs `{document_id}-chunk-{index}`.
6. Implement safe re-ingestion: unchanged documents must not create duplicate chunks. Produce counts by source type, skipped files and errors.
7. Close and reopen ChromaDB in a fresh process; retrieve one known chunk from each source group and print its source metadata.

## Required functions
`load_documents()`, `normalise_documents()`, `validate_metadata()`, `chunk_documents()`, `index_documents()`, `reindex_document(document_id)`, `get_ingestion_report()`.

## Acceptance checks
- At least 19 source documents indexed.
- Every chunk has required metadata.
- Malformed document is rejected with filename and reason.
- Re-ingestion does not inflate the collection with duplicates.
- Fresh-process retrieval returns correct text and provenance.

**Demo:** Show ingestion report, one chunk from each source group, metadata and persistence after restart.

**Deliverables:** source corpus, notebook experiment, reusable ingestion code, ChromaDB setup, report and tests.
