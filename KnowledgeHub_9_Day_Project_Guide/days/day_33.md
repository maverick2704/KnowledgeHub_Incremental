# Day 33 — Grounded RAG, Hybrid Search, Reranking and Evaluation

**Business objective:** Officers need accurate answers to policy and process questions, supported by exact source references. KnowledgeHub must not treat old claim outcomes as policy rules.

## Tasks
1. Build baseline dense RAG over Day 32 ChromaDB. For each question, retrieve top 8 chunks, pass original question + context to Gemini and return `answer`, `citations`, `retrieved_chunks`, `abstained`.
2. Prompt requirements: answer only from supplied context; cite document ID and section/page; distinguish policy/SOP/historical case; abstain when evidence is insufficient; never infer an individual claim's facts from general documents.
3. Build BM25 over the same chunk corpus. Retrieve top 8 from dense and top 8 from BM25. Fuse using Reciprocal Rank Fusion with `k=60`, deduplicate by chunk ID and keep top 8.
4. Add a cross-encoder reranker over the fused candidates; return top 5. Log rankings before and after reranking. Do not confuse BM25 with cross-encoder reranking.
5. Create 20 golden questions: 8 policy, 6 SOP, 4 historical-case lookup, 2 unanswerable. Store expected source document IDs and key answer facts.
6. Compare dense-only, BM25-only, hybrid RRF and hybrid+reranker on the same questions. Report Recall@5 and MRR for retrieval; citation validity, faithfulness and abstention accuracy for answers.
7. Expose `POST /knowledge/query` with `question`, optional `source_types`, `top_k` and `session_id`.

## Required example questions
- “What documents must be collected before a surveyor is assigned?”
- “Does third-party-only cover damage to the policyholder's own vehicle?”
- “What is the process for validating a repair estimate?”
- One question about a historical case by its case ID.
- Two questions whose answers are deliberately absent.

## Acceptance checks
Citations must point to passages actually passed to Gemini. Unanswerable questions must abstain. Historical case examples must not be represented as policy clauses. Evaluation compares all four retrieval configurations.

**Demo:** Ask two answerable and one unanswerable question; show citations, ranked candidates and evaluation comparison.

**Deliverables:** RAG service, BM25, RRF, reranker, golden set, evaluation report, endpoint and tests.
