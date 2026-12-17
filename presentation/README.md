# KnowledgeHub — Presentation Notes

Use this file as a simple guide while presenting the project. [Open the matching slide-style PDF](KnowledgeHub_Project_Presentation.pdf).

## The project in one sentence

KnowledgeHub helps a motor insurance claims officer look up claim and policy information, check supporting evidence, and prepare a claim for a human reviewer.

It gives decision support. It does not approve claims or issue payments automatically.

## A simple way to explain it

> “A claims officer opens a claim or asks KnowledgeHub a question. The app checks structured claim and policy records, searches the policy and procedure documents, and shows its findings with sources. If a claim needs a decision, a human reviewer checks it and records the decision.”

## Who uses the app?

- **Claims officer:** asks Knowledge Chat questions, opens a claim, and runs a preliminary assessment.
- **Reviewer:** reads the assessment and citations, then records a decision such as approve, request more information, or override the recommendation.

## The simple flow

```mermaid
flowchart LR
    Officer[Claims officer] --> UI[Streamlit workspace]
    UI --> API[FastAPI backend]
    API --> Chat[Knowledge Chat]
    API --> Assessment[Claim assessment workflow]
    Chat --> Supervisor[Chat supervisor]
    Supervisor --> PolicyAgent[Policy specialist]
    Supervisor --> EvidenceAgent[Evidence specialist]
    Supervisor --> History[Review history]
    Assessment --> Policy[Policy and coverage check]
    Assessment --> Evidence[Search claim evidence]
    Assessment --> Estimate[Repair estimate]
    Policy --> Findings[Assessment with findings and citations]
    Evidence --> Findings
    Estimate --> Findings
    Findings --> Reviewer[Human review]
    Reviewer --> Checkpoint[SQLite checkpoint and audit]
```

## What happens during a claim assessment?

1. The app loads the claim from the synthetic claims JSON file.
2. It checks the policy number, incident date, damage type, and the training coverage rules.
3. It searches the indexed policies and procedures for relevant passages.
4. It checks evidence recorded as present, missing, or conditional.
5. It calculates an indicative repair estimate from the rate card.
6. It displays the **Policy findings** and **Evidence findings** separately, with source citations where available.
7. A reviewer can inspect the report and record a human decision.

The policy and evidence findings are simple specialist checks over the project data and retrieved documents. The Claim assessment workflow is a fixed sequence of steps; it does not make a final claim decision.

## What Knowledge Chat can answer

- Claim details and follow-up questions about the currently selected claim.
- Policy records, coverage rules, and repair rate card information.
- Questions about policies and procedures found in the indexed PDFs, with citations.
- The latest reviewer request or decision for the selected claim.

Knowledge Chat uses a supervisor to route questions to the appropriate specialist or lookup. Its recent chat context is held in memory while the API process is running. It is not long-term chat memory and does not survive an API restart.

## Main parts of the app

| Part | In simple words |
| --- | --- |
| Streamlit | The screens the officer and reviewer use. |
| FastAPI | Receives requests from the screens and sends back results. |
| LangGraph | Runs claim assessment and pauses/resumes the human review workflow. |
| Gemini | Helps route and answer Knowledge Chat questions using supplied facts and passages. |
| ChromaDB | Stores searchable passages from the project PDFs. |
| JSON files | Store the demo claims, policies, coverage rules, and rate card. |
| SQLite | Stores review checkpoints and case audit history. |

## What the data contains

- **19 synthetic PDFs** with policy wording and operating procedures.
- **20 synthetic claims**, including the 10 new examples `CLM-1011` through `CLM-1020`.
- **10 policy records**, coverage training rules, and one repair rate card.

The claims and policies are made-up examples for learning and presentation. The new claims reuse existing policy records; no new PDF policy documents were added for them.

## Good demo examples

Open **Claim assessment** and try:

- `CLM-1011` — windscreen damage under an active comprehensive policy.
- `CLM-1012` — own-vehicle damage with third-party-only cover.
- `CLM-1013` — accidental damage with a missing close-up photo.
- `CLM-1015` — incident after the listed policy expired.
- `CLM-1018` — theft claim with missing documents.
- `CLM-1019` — engine failure with no collision reported.

In **Knowledge Chat**, try:

- “Summarize CLM-1013 in two lines.”
- “What evidence is missing for CLM-1018?”
- “What does POLICY-5001 cover?”
- “What did the review request for CLM-1003?”

The output depends on the current demo records and available indexed passages. A coverage result of “needs review” is a prompt for a human reviewer, not an approval.

## How to run the demo

Open two terminals in the project folder. Activate the virtual environment in both.

Terminal 1 — start the API:

```sh
. .venv/bin/activate
python -m uvicorn knowledgehub.api.main:app --app-dir src
```

Terminal 2 — start the Streamlit screens:

```sh
. .venv/bin/activate
python -m streamlit run streamlit_app.py
```

Open `http://127.0.0.1:8501`. The local `.env` needs a Gemini API key for Gemini-powered answers. Document search also needs the ChromaDB index created by `python scripts/ingest_all.py`.

## Useful presentation reminder

This is a learning demo with synthetic data. It does not accept claim photo uploads, automatically settle claims, or save long-term chat memories. Review decisions and audit history are saved separately from temporary chat context.
