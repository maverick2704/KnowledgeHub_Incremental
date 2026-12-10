from datetime import datetime
import re
from uuid import uuid4

import streamlit as st

from frontend.api_client import ApiError, assessment_events, request


st.set_page_config(page_title="KnowledgeHub", page_icon=":material/folder_open:", layout="wide")
st.markdown("""
<style>
    .block-container {max-width: 1150px; padding-top: 4rem; padding-bottom: 3rem;}
    .workspace-heading {
        background: linear-gradient(112deg, #11263f 0%, #183653 72%, #164650 100%);
        border-radius: 18px; padding: 1.65rem 1.9rem; margin-bottom: 1.2rem;
        color: #f5fbff; border-left: 5px solid #50c5ac;
    }
    .workspace-heading h1 {font-size: 2.35rem; letter-spacing: -0.05em; margin: 0; padding: 0; color: #fff;}
    .workspace-heading p {color: #d5e6ef; margin: .4rem 0 0; line-height: 1.5;}
    [data-testid="stSidebar"] {border-right: 1px solid #d7e1ec;}
    [data-testid="stMetric"] {
        border: 1px solid #dce5ee; border-radius: 12px; background: #fff; padding: .85rem 1rem;
    }
    [data-testid="stMetricValue"] {font-size: 1.35rem;}
    [data-testid="stVerticalBlockBorderWrapper"] {border-radius: 12px;}
    @media (max-width: 600px) {
        .block-container {padding-top: 4.25rem;}
        .workspace-heading {padding: 1.15rem;}
        .workspace-heading h1 {font-size: 1.8rem;}
    }
</style>
""", unsafe_allow_html=True)


SOURCE_LABELS = {"policy": "Policies", "sop": "Procedures", "historical_claim": "Historical claims"}
DECISION_LABELS = {
    "approve": "Approve progression",
    "request_more_information": "Request more information",
    "override": "Override recommendation",
}
PAGES = {
    "Knowledge search": "Ask about policies, procedures, or previous cases and check the sources.",
    "Claim assessment": "Open a claim, check coverage, and prepare it for human review.",
    "Human review": "Record the reviewer’s decision and inspect the case audit.",
}


def readable(value):
    return str(value).replace("_", " ").capitalize() if value else "Unavailable"


def valid_claim(value):
    claim_id = value.strip().upper()
    if not re.fullmatch(r"CLM-[0-9]+", claim_id):
        st.error("Enter a claim ID such as CLM-1004.")
        return None
    return claim_id


def source_list(citations, passages=()):
    excerpts = {row["chunk_id"]: row["text"] for row in passages}
    for citation in citations:
        caption = citation.get("title") or citation["document_id"]
        details = [citation["document_id"]]
        if citation.get("page") is not None:
            details.append(f"Page {citation['page']}")
        if citation.get("section"):
            details.append(f"Section {citation['section']}")
        with st.expander(f"{caption} · {' · '.join(details)}"):
            st.caption(citation["chunk_id"])
            if citation["chunk_id"] in excerpts:
                st.text(excerpts[citation["chunk_id"]])


def knowledge_page(role):
    with st.form("knowledge_question"):
        question = st.text_area(
            "Your question", height=95, max_chars=2000,
            placeholder="Does third-party-only cover damage to my own vehicle?",
        )
        left, right = st.columns([2, 1])
        source_options = [source for source in SOURCE_LABELS if role == "reviewer" or source != "historical_claim"]
        sources = left.multiselect("Sources", source_options, format_func=SOURCE_LABELS.get,
                                   placeholder="All sources available to your role")
        method = right.selectbox("Search method", ["hybrid", "dense", "bm25"],
                                 format_func={"hybrid": "Hybrid", "dense": "Vector", "bm25": "Keyword"}.get)
        submitted = st.form_submit_button("Search knowledge", type="primary", icon=":material/search:")
    key = f"knowledge_{role}"
    if submitted:
        st.session_state.pop(key, None)
        if not question.strip():
            st.warning("Enter a question first.")
        else:
            try:
                with st.spinner("Searching the knowledge base…"):
                    result = request("POST", "/knowledge/query", role, body={
                        "question": question.strip(), "source_types": sources, "retrieval_method": method,
                    })
                    st.session_state[key] = (question.strip(), result)
            except ApiError as error:
                st.error(str(error))
    if key in st.session_state:
        question, result = st.session_state[key]
        with st.container(border=True):
            st.subheader("Answer")
            st.caption(question)
            if result["abstained"]:
                st.info(result["answer"])
            else:
                st.markdown(result["answer"])
        if result["citations"]:
            st.subheader("Sources")
            source_list(result["citations"], result["retrieved_chunks"])


def run_assessment(claim_id, role):
    report = None
    with st.status("Running assessment…", expanded=True) as progress:
        try:
            for event in assessment_events(claim_id, role):
                st.write(event["message"])
                if event["event"] in {"failed", "completed"}:
                    report = event.get("report")
                    state = "error" if event["event"] == "failed" else "complete"
                    progress.update(label="Assessment needs attention" if state == "error" else "Assessment ready", state=state)
                    return report
        except ApiError as error:
            st.error(str(error))
        progress.update(label="Assessment interrupted", state="error")
    return report


def show_assessment(report):
    metrics = st.columns(3)
    metrics[0].metric("Coverage result", readable(report["coverage_result"]))
    metrics[1].metric("Indicative estimate", f"₹{report['estimate']['total']:,.0f}"
                      if report["estimate"].get("ok") else "Unavailable")
    metrics[2].metric("Next status", readable(report["status"]))
    with st.container(border=True):
        st.subheader("Preliminary assessment")
        st.write(report["recommendation"])
        st.caption(report["uncertainty"])
        if report["missing_information"]:
            st.warning("Missing evidence: " + ", ".join(item.replace("_", " ") for item in report["missing_information"]))
        if report["conditional_evidence"]:
            st.caption("Confirm if required: " + ", ".join(item.replace("_", " ") for item in report["conditional_evidence"]))
        if report["errors"]:
            st.warning("Some assessment steps were unavailable. Check the trace below.")

    specialists = report.get("specialist_findings")
    if specialists:
        with st.expander("Specialist findings"):
            policy, evidence = st.columns(2)
            with policy:
                st.markdown("**Policy**")
                clauses = specialists["policy"]["applicable_clauses"]
                st.write(", ".join(clauses) if clauses else "No applicable clauses were identified.")
            with evidence:
                st.markdown("**Evidence**")
                st.write(specialists["evidence"]["next_step"])
    if report["citations"]:
        st.subheader("Evidence sources")
        source_list(report["citations"])
    with st.expander("Execution trace"):
        st.dataframe(report["trace"], hide_index=True, width="stretch")


def claim_page(role):
    key = f"claim_workspace_{role}"
    with st.form("claim_lookup"):
        entered = st.text_input("Claim ID", value="CLM-1004", max_chars=30)
        opened = st.form_submit_button("Open claim", type="primary", icon=":material/folder_open:")
    if opened:
        st.session_state.pop(key, None)
        claim_id = valid_claim(entered)
        if claim_id:
            try:
                found = request("GET", f"/claims/{claim_id}", role)["claim"]
                st.session_state[key] = {"claim": found, "submission_key": str(uuid4())}
            except ApiError as error:
                st.error(str(error))
    workspace = st.session_state.get(key)
    if not workspace:
        st.caption("Try CLM-1004 for the demo or CLM-1003 for a case with missing photos.")
        return

    claim = workspace["claim"]
    claim_id = claim["claim_id"]
    st.subheader(claim_id)
    st.write(claim["reported_description"])
    facts = st.columns(3)
    facts[0].metric("Claim status", readable(claim["claim_status"]))
    facts[1].metric("Policy", claim["policy_number"])
    facts[2].metric("Incident date", claim["incident_date"])

    if st.button("Run preliminary assessment", type="primary", icon=":material/fact_check:"):
        workspace.pop("report", None)
        workspace["report"] = run_assessment(claim_id, role)
    report = workspace.get("report")
    if report and "coverage_result" in report:
        show_assessment(report)
    actions = st.columns(2)
    if actions[0].button("Send for human review", icon=":material/send:"):
        try:
            with st.spinner("Preparing review request…"):
                review = request("POST", f"/claims/{claim_id}/submit-for-review", role,
                                 headers={"Idempotency-Key": workspace["submission_key"]})
            workspace["review_id"] = review["review_id"]
            st.session_state["review_handoff"] = {"review_id": review["review_id"], "claim_id": claim_id}
        except ApiError as error:
            st.error(str(error))
    if actions[1].button("Find supporting excerpts", icon=":material/library_books:"):
        workspace.pop("research", None)
        try:
            workspace["research"] = request("POST", f"/claims/{claim_id}/evidence-research", role)
        except ApiError as error:
            st.error(str(error))
    if workspace.get("review_id"):
        st.success("Review request created. Open Human review with the reviewer role.")
        st.code(workspace["review_id"], language=None)
    if "research" in workspace:
        research = workspace["research"]
        st.subheader("Research findings")
        for finding in research["findings"]:
            st.write(finding["statement"])
        if research["status"] == "partial":
            st.warning("Some supporting evidence was unavailable.")
        evidence = research["evidence"]
        source_list([item["citation"] for item in evidence], [
            {"chunk_id": item["citation"]["chunk_id"], "text": item["excerpt"]} for item in evidence
        ])


def review_page(role):
    if role != "reviewer":
        st.info("Switch to Reviewer in the sidebar to record a decision or read the audit.")
        return
    handoff = st.session_state.get("review_handoff", {})
    review_id = st.text_input("Review ID", value=handoff.get("review_id", ""), max_chars=50).strip()
    load_review = st.button("Load review", icon=":material/folder_open:")
    if load_review or (review_id and review_id == handoff.get("review_id")
                       and review_id != st.session_state.get("last_loaded_review")):
        st.session_state.pop("review_preview", None)
        st.session_state["last_loaded_review"] = review_id
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", review_id):
            st.error("Paste the review ID returned when the claim was submitted.")
        else:
            try:
                st.session_state["review_preview"] = request("GET", f"/reviews/{review_id}", role)
            except ApiError as error:
                st.error(str(error))

    preview = st.session_state.get("review_preview")
    if preview and preview["review_id"] == review_id:
        with st.container(border=True):
            st.subheader(preview["claim_id"])
            st.write(preview["original_recommendation"])
            st.caption(f"Review status · {readable(preview['status'])}")
        with st.expander("Read the submitted assessment"):
            show_assessment(preview["preliminary_report"])

    decision = st.selectbox("Decision", list(DECISION_LABELS), format_func=DECISION_LABELS.get)
    with st.form("review_decision"):
        reviewer_id = st.text_input("Reviewer name or ID", value="demo-reviewer", max_chars=80)
        reason = st.text_area("Reason", max_chars=1000)
        recommendation = st.text_input("New recommendation", max_chars=1000) if decision == "override" else None
        items = st.text_area("Missing items, one per line", placeholder="Leave blank to use the items already on the report."
                             ) if decision == "request_more_information" else ""
        submitted = st.form_submit_button("Record decision", type="primary", icon=":material/check_circle:")

    if submitted:
        st.session_state.pop("review_result", None)
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", review_id.strip()):
            st.error("Paste the review ID returned when the claim was submitted.")
        elif not reviewer_id.strip():
            st.error("Enter your reviewer name or ID.")
        elif decision == "override" and (not recommendation.strip() or len(reason.strip()) < 10):
            st.error("Enter a new recommendation and a reason of at least 10 characters.")
        else:
            body = {"decision": decision, "reviewer_id": reviewer_id.strip(), "reason": reason.strip() or None,
                    "recommendation": recommendation, "missing_items": [line.strip() for line in items.splitlines() if line.strip()]}
            try:
                result = request("POST", f"/reviews/{review_id.strip()}/decision", role, body=body)
                st.session_state["review_result"] = result
                st.session_state["review_preview"] = result
                st.session_state.pop("audit_result", None)
            except ApiError as error:
                st.error(str(error))

    result = st.session_state.get("review_result")
    if result and result["review_id"] != review_id:
        result = None
    if result:
        st.success(f"Decision recorded · {readable(result['status'])}")
        with st.container(border=True):
            st.write("Original recommendation")
            st.caption(result["original_recommendation"])
            if result["reviewer_decision"].get("recommendation"):
                st.write("Reviewer recommendation")
                st.caption(result["reviewer_decision"]["recommendation"])

    st.subheader("Case audit")
    with st.form("case_audit"):
        default = result["claim_id"] if result else handoff.get("claim_id", "CLM-1004")
        case = st.text_input("Case ID", value=default, max_chars=30)
        audit_requested = st.form_submit_button("Load audit", icon=":material/history:")
    if audit_requested:
        st.session_state.pop("audit_result", None)
        case_id = valid_claim(case)
        if case_id:
            try:
                st.session_state["audit_result"] = request("GET", f"/cases/{case_id}/audit", role)
            except ApiError as error:
                st.error(str(error))
    audit = st.session_state.get("audit_result")
    if audit:
        if audit["events"]:
            st.caption(audit["case_id"])
            for event in reversed(audit["events"]):
                with st.container(border=True):
                    st.markdown(f"**{readable(event['event'])}**")
                    timestamp = datetime.fromisoformat(event["timestamp"]).strftime("%d %b %Y · %H:%M UTC")
                    st.caption(f"{timestamp} · {readable(event.get('new_status'))}")
                    if event.get("reviewer_id"):
                        st.write(f"Reviewer: {event['reviewer_id']}")
                    if event.get("reason"):
                        st.write(event["reason"])
                    if event.get("missing_items"):
                        st.write("Missing items: " + ", ".join(
                            item.replace("_", " ") for item in event["missing_items"]
                        ))
        else:
            st.info(f"No audit events for {audit['case_id']} in this API session.")


with st.sidebar:
    st.title("KnowledgeHub")
    st.caption("Motor claims workspace")
    page = st.radio("Workspace", list(PAGES))
    role = st.radio("Demo role", ["officer", "reviewer"], format_func=str.capitalize, horizontal=True)
    st.divider()
    try:
        request("GET", "/health")
        st.success("Knowledge base ready", icon=":material/check_circle:")
    except ApiError as error:
        st.warning(str(error))
    st.caption("Fictional claims · local demo")

st.markdown(
    f'<header class="workspace-heading"><h1>{page}</h1><p>{PAGES[page]}</p></header>',
    unsafe_allow_html=True,
)
{"Knowledge search": knowledge_page, "Claim assessment": claim_page, "Human review": review_page}[page](role)
