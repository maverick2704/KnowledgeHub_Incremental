# KnowledgeHub

KnowledgeHub is a motor claims assistant built one day at a time. Day 32 builds the searchable document collection used by the later lessons.

## Day 32 setup

The project uses Python 3.10 or later. Select `.venv` as the Python interpreter and notebook kernel in VS Code.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

Fill in `GEMINI_API_KEY` in the local `.env` file. If that file is missing, copy `.env.example` to `.env`.

The supplied PDFs and metadata live in `KnowledgeHub_Synthetic_Data_Pack/`. All 19 PDFs and their records in `metadata/document_metadata.json` use December 9, 2026 as their synthetic document version date. Dates on individual policy contracts describe those contracts and cannot supply document version dates.

## Ingest and inspect

Run these commands from the project root.

```sh
python scripts/ingest_all.py
python scripts/ingest_all.py
python scripts/ingest_all.py --verify
```

The first run lists imported documents and errors. The second should report the existing files as skipped and show the same chunk count. The third starts a new process and reads one known chunk per source type. Use `python scripts/ingest_all.py --reindex POL-001` after updating one document.

The pipeline uses pypdf, a recursive text splitter, Gemini text embeddings and persistent ChromaDB. Chroma stores the text, numerical embedding and source metadata together under IDs such as `POL-001-chunk-0`. The Day 32 notebook compares chunk sizes and explores local sentence embeddings. [Gemini embedding guide](https://ai.google.dev/gemini-api/docs/embeddings)

Run the local checks with `python -m unittest discover -s tests -v`. They use a temporary store and test vectors, so they work before you add a key or document dates.

[Day 32 presentation notes](day_documentation/Day_32.pdf)

## Day 33 | Ask a question and see the sources

After the Day 32 collection is populated, open the API locally.

```sh
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn knowledgehub.api.main:app --app-dir src
```

Open the interactive API at `http://127.0.0.1:8000/docs`. Try `POST /knowledge/query` with this body.

```json
{"question":"Does third-party-only cover damage to the policyholder's own vehicle?"}
```

The API defaults to hybrid search and accepts `retrieval_method` values `dense`, `bm25` and `hybrid`. You can also pass `source_types` (policy, sop, historical_claim), `top_k` and an optional `session_id`. The endpoint returns the answer, citations, retrieved chunks, and whether it abstained. It is served on localhost for the synthetic-data demo. This is the endpoint the Streamlit frontend can call.

In `.env`, `GEMINI_ANSWER_MODEL=gemini-3.5-flash-lite` selects the model that writes answers and `GEMINI_EMBEDDING_MODEL=gemini-embedding-001` selects the model that creates vectors for ChromaDB. Copy these settings from `.env.example` if you created your `.env` earlier. [Gemini structured output guide](https://ai.google.dev/gemini-api/docs/structured-output)

### Compare the search methods

```sh
python scripts/evaluate_day_33.py --offline
python scripts/evaluate_day_33.py
python scripts/evaluate_day_33.py --answers
```

The first command measures BM25 directly on the PDFs without an API key or a ChromaDB collection. The second compares retrieval for all three methods against the same 20 questions. The third also generates answers and checks citation pointers and abstention. Reports are written to `storage/day_33_evaluation.json` unless you pass `--output`.

To judge faithfulness, compare each generated answer with its cited passages. Set the row's `faithful` field to `true` when its claims are supported or `false` when they aren't. Leave it as `null` for rows you aren't grading. Run `python scripts/evaluate_day_33.py --review storage/day_33_evaluation.json` to summarize the reviewed rows.

[Day 33 presentation notes](day_documentation/Day_33.pdf)
