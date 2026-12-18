# KnowledgeHub | Project Presentation Guide

This guide follows the simple business-review structure of the reference slides, but describes the KnowledgeHub project in this repository. The matching eight-slide PDF is [KnowledgeHub_Project_Presentation.pdf](KnowledgeHub_Project_Presentation.pdf).

## 1. Project overview

KnowledgeHub is an educational motor-insurance workspace. A claims officer can ask about claim and policy information, check a claim’s recorded evidence, and prepare a preliminary assessment. A reviewer can inspect that assessment and record a decision.

**Key point:** the app gathers facts and helps prepare a review. It does not approve a real claim, issue payment, or authorize repairs.

### People using the app

- **Claims officer:** opens a claim by ID, asks questions in Knowledge Chat, runs the assessment, and can send it to human review.
- **Reviewer:** opens the review using its review ID, inspects the report and sources, and records a decision.

All claims and policies in the demo are synthetic.

## 2. High-level architecture

```mermaid
flowchart LR
    Person[Claims officer or reviewer] --> UI[Streamlit workspace]
    UI --> API[FastAPI backend]
    API --> Chat[Knowledge Chat]
    API --> Assessment[Claim assessment workflow]
    Chat --> Supervisor[Chat supervisor]
    Supervisor --> PolicyAgent[Policy specialist]
    Supervisor --> EvidenceAgent[Evidence specialist]
    Supervisor --> History[Review history]
    Assessment --> Facts[Claim and policy JSON]
    Assessment --> Docs[ChromaDB document search]
    Assessment --> Rate[Repair rate card]
    Facts --> Findings[Assessment report]
    Docs --> Findings
    Rate --> Findings
    Findings --> Review[Human review workflow]
    Review --> SQLite[(SQLite checkpoint and audit)]
```

| Part | What it does |
| --- | --- |
| Streamlit | Shows the Knowledge Chat, Claim assessment and Human review screens. |
| FastAPI | Receives UI requests, checks the demo role key and returns results. |
| LangGraph | Runs the assessment steps and the pause/resume review workflow. |
| Gemini | Helps route and answer Knowledge Chat questions using supplied facts and retrieved passages. |
| ChromaDB | Stores text chunks from the policy and procedure PDFs for searching. |
| JSON files | Store the demo claims, policy records, coverage rules and rate card. |
| SQLite | Saves review checkpoints and case audit history. |

## 3. From documents to search results

```mermaid
flowchart LR
    PDFs[Policy and procedure PDFs] --> Extract[Extract text and page details]
    Extract --> Split[Split text into chunks]
    Split --> Embed[Gemini creates embeddings]
    Embed --> Store[(ChromaDB)]
    Question[User question] --> Filter[Apply role and source filters]
    Filter --> Search[Vector and keyword search]
    Store --> Search
    Search --> Answer[Gemini answers from retrieved passages]
    Answer --> Cite[Check cited chunk IDs and show citations]
```

The search can use vector, BM25 keyword, or hybrid retrieval. A citation points to the retrieved document and page so the user can inspect the source. The app checks that the answer’s cited chunk IDs came from the retrieved passages; it does not check every statement in the answer.

## 4. How claim assessment works

Claim assessment uses a fixed, easy-to-follow workflow:

1. Load a claim from `KnowledgeHub_Synthetic_Data_Pack/structured_data/claims.json`.
2. Check its policy record, incident date, damage type and training coverage rule.
3. Search the indexed policy and procedure documents for related passages.
4. Compare evidence recorded on the claim with its missing and conditional items.
5. Calculate an indicative estimate from `rate_card.json`.
6. Show a report with separate **Policy findings** and **Evidence findings**, the estimate, and available citations.

The policy and evidence findings are specialist checks over the structured data and retrieved passages. The assessment graph itself is a fixed sequence; the Knowledge Chat supervisor is a separate part of the app.

## 5. Knowledge Chat and specialist routing

Knowledge Chat has a supervisor that decides which route fits a question:

- **Claim details:** reads a stored claim and answers a focused question.
- **Policy:** checks policy facts and policy passages.
- **Evidence:** checks recorded evidence and procedure passages.
- **History:** reads the latest recorded reviewer decision for a claim.
- **Document search:** answers general policy or procedure questions using RAG citations.

For example, “What did the reviewer request for CLM-1003?” checks the case audit. “What does POLICY-5001 say about cover?” can use the policy record or retrieved policy wording, depending on the question.

Knowledge Chat keeps a few recent turns in the running API process so follow-up questions can refer to context. This short-term context is temporary and is not saved as long-term chat memory. Review records are saved separately in SQLite.

## 6. Human review and saved progress

```mermaid
flowchart LR
    Officer[Officer submits assessment] --> Findings[Policy and evidence findings]
    Findings --> Pause[Pause for reviewer]
    Pause --> Saved[(SQLite checkpoint)]
    Saved --> Decision[Reviewer records decision]
    Decision --> Resume[Resume and save audit event]
```

The reviewer can approve the preliminary assessment for progression, request more information, or override the recommendation with a reason. The original assessment remains available in the review record. The decision does not change the underlying coverage rule or trigger a payment.

## 7. Demo case: CLM-1013

`CLM-1013` is a synthetic rear-door damage claim linked to `POLICY-5003`.

- The policy is active on the incident date. The training rule returns **needs review** for accidental own-vehicle damage.
- The claim record lists a missing close-up damage photo.
- The indicative estimate is based on the project’s SUV labour rate and moderate severity factor.
- The assessment screen displays policy findings, evidence findings, citations where available, and the next step.

Other useful claims: `CLM-1012` shows third-party-only cover, `CLM-1015` has an expired policy, `CLM-1018` is a theft case with missing documents, and `CLM-1019` has an engine failure with no collision reported.

## 8. How to run and present it

The project contains 19 synthetic PDFs, 20 demo claims, 10 policy records, coverage rules and one rate card. Ingest the PDFs before using document search or claim assessment.

Run these commands from the project folder in two terminals. Activate `.venv` in each terminal.

**Terminal 1 — FastAPI:**

```sh
. .venv/bin/activate
python -m uvicorn knowledgehub.api.main:app --app-dir src
```

**Terminal 2 — Streamlit:**

```sh
. .venv/bin/activate
python -m streamlit run streamlit_app.py
```

Open `http://127.0.0.1:8501`. The local `.env` needs the Gemini key for model-powered answers. If the document index does not exist yet, run:

```sh
python scripts/ingest_all.py
```

### Suggested presentation flow

1. Ask Knowledge Chat: “What does POLICY-5001 cover?” Show the answer and citation.
2. Open `CLM-1013` in Claim assessment and point out the separate policy and evidence findings.
3. Send the assessment for review, switch to Reviewer, open the returned review ID, and record a decision.
4. Show the workflow checkpoint and case audit.

### Project scope

The app uses synthetic data and provides preliminary decision support. It does not include photo upload, long-term chat memory, automatic settlement, or payment processing.
