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

Open the interactive API at `http://127.0.0.1:8000/docs` and authorize with a local role key from the Day 34 setup below. Try `POST /knowledge/query` with this body.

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

## Day 34 | Filter documents by role

Use a local role key to open the Day 33 endpoint. The Gemini key is still used by the backend to call Gemini. The two KnowledgeHub keys identify which role is calling the API.

- `KNOWLEDGEHUB_CLAIMS_OFFICER_KEY` can read shared and officer documents.
- `KNOWLEDGEHUB_CLAIMS_REVIEWER_KEY` can also read reviewer documents, including historical claims.

For a fresh setup, add two different secret values to these entries in your local `.env`. In FastAPI's interactive docs, click **Authorize**, enter the role key, and run `POST /knowledge/query`. In Streamlit, send it in the `X-KnowledgeHub-Key` request header from Python. Missing or invalid keys receive a 401 response.

```json
{
  "question": "What does the comprehensive policy cover?",
  "source_types": ["policy"],
  "department": "motor_claims",
  "version": "1.0",
  "as_of": "2026-12-09"
}
```

The extra filters are optional and work together. The `as_of` date includes documents effective on or before that date. The result shows `applied_filters` so you can see what was used. Each question is searched independently.

[Day 34 presentation notes](day_documentation/Day_34.pdf)

## Day 35 | Claim tools and Gemini function calling

Start the API and authorize with a KnowledgeHub role key in `http://127.0.0.1:8000/docs`. The tools read the synthetic JSON records and rate card from the data pack.

- `GET /claims/CLM-1004` reads the stored claim without calling Gemini.
- `POST /claims/assistant` lets Gemini request the three Python tools. The code validates and runs each request, returns its result to Gemini, and includes those same results in the API response.

Try this request body for all three tools.

```json
{"question":"Review CLM-1004. What is its current status, what does the coverage check say, and what is the indicative repair estimate?"}
```

The stored status is **under review**, the policy was active and coverage **needs review**, and the rate-card estimate is **INR 29,500**. The source claim's recorded estimate is **INR 42,000**. These are separate fields. Try `{"question":"Review CLM-9999."}` for a controlled `CLAIM_NOT_FOUND` result. Look at the API terminal for tool names, validated arguments, status, duration, and any error code. [Gemini function-calling guide](https://ai.google.dev/gemini-api/docs/function-calling)

[Day 35 presentation notes](day_documentation/Day_35.pdf)

## Day 36 | Run a preliminary assessment

With the corpus indexed, start FastAPI and authorize with a KnowledgeHub role key. In `http://127.0.0.1:8000/docs`, open `POST /claims/{claim_id}/preliminary-assessment`. Enter a claim ID in the path and click **Execute**. There is no request body.

| Try this claim | Expected route |
| --- | --- |
| `CLM-1004` | `ready_for_human_review` |
| `CLM-1005` | `needs_review` because the policy expired before the incident |
| `CLM-1003` | `needs_information` because close-up damage photos are missing |
| `CLM-9999` | `claim_not_found` with HTTP 404 |

LangGraph runs the Python tools in a fixed order. This endpoint uses the existing BM25 search with role filters to retrieve policy and SOP evidence and assembles the report from structured results. It can run without a live Gemini call once ingestion is complete. Each request keeps its workflow state in memory for the duration of the run. In the response, `trace` shows the steps, timings, and summaries. [LangGraph graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)

[Day 36 presentation notes](day_documentation/Day_36.pdf)

## Day 37 | Send a claim for human review

Keep the local API running while you submit and decide a review. In FastAPI, authorize with the officer key and run `POST /claims/CLM-1003/submit-for-review` without a request body. The policy and evidence findings appear under `preliminary_report.specialist_findings`. Copy the returned `review_id` while the status is `pending_human_review`.

Switch authorization to the reviewer key and use `POST /reviews/{review_id}/decision`.

```json
{
  "decision": "request_more_information",
  "reviewer_id": "demo-reviewer",
  "reason": "Close-up photos are needed."
}
```

This example uses the missing items already listed on the report. You can also pass `missing_items`. Use `approve` to approve progression to the next internal step. Use `override` with a new `recommendation` and a `reason` of at least 10 characters to change the recommendation. The review record keeps the original recommendation and the reviewer's change.

While authorized as a reviewer, open `GET /cases/CLM-1003/audit` to see both events and their timestamps. The role key authorizes the decision and `reviewer_id` is a demo audit label. This workflow uses an in-memory checkpoint, so run the demo in one API process. Restarting or reloading the API clears its review requests and audit events. [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)

[Day 37 presentation notes](day_documentation/Day_37.pdf)

## Day 38 | Collect evidence for one claim

In FastAPI, authorize with a KnowledgeHub role key and open `POST /claims/{claim_id}/evidence-research`. Enter `CLM-1004` and click **Execute**. There is no request body.

- `findings` lists the claim facts and coverage check, each with its source record or rule.
- `evidence` contains up to five policy and procedure passages, each with a document ID, page, and excerpt.
- `tool_calls` shows what ran. A normal request uses three calls, and the workflow has a five-call cap. An unknown claim stops after the lookup and returns 404.

The workflow reuses the Day 36 role-filtered BM25 evidence search. It checks coverage before searching so the applicable policy clauses can direct the search. The research uses the local corpus and structured claim data.

[Day 38 presentation notes](day_documentation/Day_38.pdf)

## Day 39 | Show progress and handle temporary failures

Authorize in FastAPI and try `GET /claims/CLM-1004/assessment-stream`. Each server-sent event includes a step name, claim ID, execution ID, and timestamp. The final `completed` event carries the preliminary report. Try `CLM-9999` to see a `failed` event. Streaming an assessment does not create a review request. You can create one using the separate Day 37 submission endpoint.

To test duplicate protection, submit the same claim twice through `POST /claims/{claim_id}/submit-for-review` and enter the same `idempotency-key` header in Swagger for both requests. You should get the same review ID. Use a different key for a new submission. The review and its key last for the lifetime of the API process.

Gemini requests time out after 15 seconds per attempt. Temporary failures receive up to two retries with short backoff. Local Chroma reads have a five-second wait limit. If answer generation is unavailable, the knowledge endpoint still returns the allowed citations. When embeddings are also unavailable, it uses BM25 to find those passages. [Google GenAI SDK timeout options](https://googleapis.github.io/python-genai/genai.html)

[Day 39 presentation notes](day_documentation/Day_39.pdf)
