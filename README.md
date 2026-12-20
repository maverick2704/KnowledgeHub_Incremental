# KnowledgeHub

KnowledgeHub is a motor claims assistant built one day at a time. Day 32 builds the searchable document collection used by the later lessons.

For a simple project overview and presentation flow, see the [presentation guide](presentation/README.md) and [presentation PDF](presentation/KnowledgeHub_Project_Presentation.pdf).

## Run the Streamlit workspace

Complete the Python setup and document ingestion below, then keep two terminals open in the project folder. Use the same virtual environment in both.

Start FastAPI in the first terminal.

```sh
python -m uvicorn knowledgehub.api.main:app --app-dir src
```

Start Streamlit in the second terminal.

```sh
python -m streamlit run streamlit_app.py
```

Open **http://127.0.0.1:8501** and sign in with one of the demo accounts shown on the screen.

| Role | Username | Password |
| --- | --- | --- |
| Claims officer | `officer` | `demo-officer` |
| Claims reviewer | `reviewer` | `demo-reviewer` |

As the officer, open **Claim assessment**, choose **CLM-1004** from the mailbox, and send it for review. Log out and sign in as the reviewer. Open the claim from **Human review**, inspect the findings, and record a decision. The decision appears on the officer's claim card and in its details. Each claim can be submitted once per demo round. **Reset claims** archives the current reviews and opens every claim for a new round.

Both accounts can use **Knowledge Chat**. The demo passwords are shown publicly on the login screen. Streamlit uses the separate API role keys from your local `.env`. If the API runs on a different port, set `KNOWLEDGEHUB_API_URL` before launching the UI.

## Day 32 setup

The project uses Python 3.10 or later. Select `.venv` as the Python interpreter in VS Code.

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

The pipeline uses pypdf, a recursive text splitter, Gemini text embeddings and persistent ChromaDB. Chroma stores the text, numerical embedding and source metadata together under IDs such as `POL-001-chunk-0`. [Gemini embedding guide](https://ai.google.dev/gemini-api/docs/embeddings)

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

The API defaults to hybrid search and accepts `retrieval_method` values `dense`, `bm25` and `hybrid`. You can also pass `source_types` (policy, sop, historical_claim), `top_k` and an optional `session_id`. The endpoint returns the answer, citations, retrieved chunks, and whether it abstained. It is served on localhost for the synthetic-data demo. The Streamlit knowledge screen calls this endpoint.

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

While authorized as a reviewer, open `GET /cases/CLM-1003/audit` to see both events and their timestamps. The role key authorizes the decision and `reviewer_id` is a demo audit label. This workflow stores its checkpoints and audit events in SQLite. Run the demo with one API process. [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)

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

To test duplicate protection, submit the same claim twice through `POST /claims/{claim_id}/submit-for-review` and enter the same `idempotency-key` header in Swagger for both requests. You should get the same review ID. Use a different key for a new submission. SQLite stores the review and its idempotency key.

Gemini requests time out after 15 seconds per attempt. Temporary failures receive up to two retries with short backoff. Local Chroma reads have a five-second wait limit. If answer generation is unavailable, the knowledge endpoint still returns the allowed citations. When embeddings are also unavailable, it uses BM25 to find those passages. [Google GenAI SDK timeout options](https://googleapis.github.io/python-genai/genai.html)

[Day 39 presentation notes](day_documentation/Day_39.pdf)

## Day 40 | Release candidate walkthrough

The FastAPI backend and its demo are ready for the synthetic-data project. Use the Streamlit workspace above or the interactive API docs at `http://127.0.0.1:8000/docs`. Run the Day 32 setup and ingestion steps first. `GET /health` returns `ready` once the local index contains chunks.

### Architecture

```mermaid
flowchart LR
    User["Officer / reviewer"] --> API["FastAPI and role keys"]
    API --> Search["Knowledge search"]
    API --> Graph["LangGraph assessment and human review"]
    Search --> Chroma["ChromaDB"]
    Search --> Gemini["Gemini answers"]
    Graph --> Search
    Graph --> Tools["Python claim, coverage and estimate tools"]
    Tools --> Data["Synthetic JSON records"]
    Graph --> Review["SQLite review and audit"]
```

```mermaid
sequenceDiagram
    actor Officer
    participant API as KnowledgeHub
    actor Reviewer
    Officer->>API: Open CLM-1004
    Officer->>API: Submit for review
    API->>API: Check coverage, retrieve evidence, calculate estimate
    API-->>Officer: Show specialist findings and pause with review ID
    Reviewer->>API: Override recommendation with a reason
    API->>API: Resume review and record both recommendations
    Reviewer->>API: Open the case audit
    API-->>Reviewer: Show submission and decision
```

| Endpoint | What to try |
| --- | --- |
| `GET /health` | Verify the knowledge base is ready. |
| `POST /knowledge/query` | Ask a policy or procedure question and inspect citations. |
| `GET /claims/{claim_id}` | Open the stored synthetic claim. |
| `POST /claims/assistant` | Ask Gemini to use the claim, coverage, and estimate tools. |
| `POST /claims/{claim_id}/preliminary-assessment` | Run the fixed LangGraph workflow. |
| `GET /claims/{claim_id}/assessment-stream` | Watch progress events. |
| `POST /claims/{claim_id}/evidence-research` | Collect up to five role-filtered excerpts. |
| `POST /claims/{claim_id}/submit-for-review` | Pause a review and get its ID. |
| `GET /reviews/{review_id}` | Open the submitted assessment as a reviewer. |
| `POST /reviews/{review_id}/decision` | Resume the review with a human decision. |
| `GET /cases/{case_id}/audit` | Inspect the review timeline. |

### Present it in about 10 minutes

1. Show the 19-document index using `python scripts/ingest_all.py --verify`.
2. Ask a policy question and show its citations. Try one unanswerable question and show abstention if Gemini is available.
3. Open `CLM-1004`. Show the coverage outcome, cited policy and SOP passages, and INR 29,500 estimate.
4. Submit the claim as an officer. Switch to the reviewer key, override the recommendation with a reason, and show both recommendations in the audit.
5. Show a progress stream and the Day 40 evaluation baseline.

Run the same officer-to-reviewer scenario automatically with `python scripts/demo_day_40.py`. Run regressions with `python -m unittest discover -s tests -v`.

### Reproduce the evaluation

```sh
python scripts/evaluate_day_33.py --answers --answer-method hybrid --output storage/day_40_evaluation.json --compare data/evaluation/day_40_baseline.json
```

Use `--retry-unavailable storage/day_40_evaluation.json` with `--output storage/day_40_evaluation.json` to retry only answers that could not be generated. Retrieval and answer scores are reported separately. Review faithfulness and relevance by comparing the generated answer to the question and cited passages, then fill in `faithful` and `relevant` and run `--review storage/day_40_evaluation.json` with the same output path. The scorecard excludes unavailable answers from answer-quality averages.

[Day 40 baseline](data/evaluation/day_40_baseline.json) · [Day 40 presentation notes](day_documentation/Day_40.pdf)

### Local index care

Use one API process for the demo. Review checkpoints and audit events survive a restart. The role keys are shared demo credentials and the reviewer ID in a decision is a demo label. The workflow always requires a human decision for claim progression. API logs include request IDs, status and timing.

For a local Chroma backup, stop the API and copy the whole `storage/chroma_db/` directory. To rebuild after changing the embedding model or source corpus, stop the API, move that directory to a backup location, and run `python scripts/ingest_all.py` and then `python scripts/ingest_all.py --verify`. To retire synthetic data, remove its PDFs and metadata and rebuild the index. Clear its older index backups when you no longer need them. All generated reports and index files under `storage/` stay out of Git.


## Knowledge Chat and checkpoint demo

1. Open **Knowledge Chat**, then ask about `CLM-1003` and follow up with “What evidence is missing?” Follow up with “Which photos should I ask for?” Open **Agent and tool activity** to show the supervisor routing to the evidence agent and the tools it used.
2. Ask “Was this policy active on the accident date?” to demonstrate the policy agent. Python still supplies the coverage result. Gemini explains it using the retrieved passages.
3. As the officer, open `CLM-1003` from **Claim assessment** and send it for review. Sign in as the reviewer, open the claim from **Human review**, and expand **Workflow checkpoint**. The next step is `await_review`.
4. Restart FastAPI, reopen the same claim from the review queue, and check that the checkpoint ID is the same. Record **Request more information** and check that the next step reads **Finished**.
5. Start a new **Knowledge Chat** for `CLM-1003` and ask “What did the reviewer request?” The saved case decision is available after the restart.

The latest four chat turns are kept in API memory for each role, session, and claim. **Start new chat** uses a fresh session. SQLite stores review checkpoints and case history in `storage/reviews.sqlite3`. Earlier reviews created under the old in-memory setup cannot be migrated after they have been cleared.

Run `python -m pytest -q` for agent routing, session isolation, tool failures, and the checkpoint restart test. The chat test questions are in `data/evaluation/claim_chat_questions.json`. [LangGraph checkpoints](https://docs.langchain.com/oss/python/langgraph/persistence)


**Knowledge Chat examples**

- “What photos are required after an accident?” searches the documents with citations. Open **Document search filters** to narrow the search.
- “What’s the deductible on POLICY-5001?” opens the stored policy record.
- “Show me the coverage rules” and “Show me the rate card” open those records.
- Open CLM-1003 in Claim assessment, then return to Knowledge Chat as the officer and ask “What did the reviewer request?” The answer uses the latest saved case decision.
