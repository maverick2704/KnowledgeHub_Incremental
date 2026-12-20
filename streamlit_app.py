from datetime import datetime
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
    .st-key-login_intro .workspace-heading {padding: 2.25rem; margin-bottom: .4rem;}
    .mailbox-label {
        color: #12796c; text-transform: uppercase; letter-spacing: .12em;
        font-size: .72rem; font-weight: 700; margin-bottom: .3rem;
    }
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
    "Knowledge Chat": "Ask about claims, policy records, procedures, coverage rules, or repair rates.",
    "Claim assessment": "Browse the claim mailbox, run assessments, and see reviewer decisions.",
    "Human review": "Open a submitted assessment, inspect its findings, and record a decision.",
}
REVIEW_STATUS = {
    "pending_human_review": ("Awaiting review", "orange"),
    "approved_for_progression": ("Approved for progression", "green"),
    "recommendation_overridden": ("Recommendation overridden", "blue"),
    "needs_information": ("More information requested", "orange"),
}
DEMO_ACCOUNTS = {
    "officer": ("officer", "demo-officer", "Open claims, run assessments, and submit them for review."),
    "reviewer": ("reviewer", "demo-reviewer", "Open the review queue and record a decision on each claim."),
}


def readable(value):
    return str(value).replace("_", " ").capitalize() if value else "Unavailable"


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


def knowledge_chat_page(role):
    sessions = st.session_state.setdefault("knowledge_chats", {})
    active_claims = st.session_state.setdefault("active_claims", {})
    if st.button("Start new chat"):
        sessions.pop(role, None)
        active_claims.pop(role, None)
    chat = sessions.setdefault(role, {"id": str(uuid4()), "turns": []})
    context = st.empty()

    with st.expander("Document search filters"):
        source_options = [source for source in SOURCE_LABELS
                          if role == "reviewer" or source != "historical_claim"]
        sources = st.multiselect("Sources", source_options, format_func=SOURCE_LABELS.get)
        method = st.selectbox("Search method", ["hybrid", "dense", "bm25"],
                              format_func={"hybrid": "Hybrid", "dense": "Vector", "bm25": "Keyword"}.get)

    def show_reply(reply):
        st.markdown(reply["answer"])
        if reply["degraded"]:
            st.info("Showing available source or record details.")
        if reply.get("record"):
            with st.expander("View source record"):
                st.json(reply["record"])
        source_list(reply["citations"], reply.get("retrieved_chunks", []))
        if reply["events"]:
            with st.expander("Agent and tool activity"):
                st.caption(f"Handled by {reply['agent']}")
                for event in reply["events"]:
                    st.write(f"{readable(event['event'])} · {event['name']}")

    for turn in chat["turns"]:
        with st.chat_message("user"):
            st.write(turn["question"])
        with st.chat_message("assistant"):
            show_reply(turn["reply"])

    question = st.chat_input("Ask a question or enter a claim or policy ID", max_chars=2000)
    if question and question.strip():
        with st.chat_message("user"):
            st.write(question)
        with st.chat_message("assistant"):
            try:
                with st.spinner("Looking up your question…"):
                    reply = request("POST", "/knowledge/chat", role, body={
                        "question": question, "session_id": chat["id"],
                        "active_claim": active_claims.get(role), "source_types": sources,
                        "retrieval_method": method,
                    })
                if reply.get("claim_id"):
                    active_claims[role] = reply["claim_id"]
                chat["turns"].append({"question": question, "reply": reply})
                show_reply(reply)
            except ApiError as error:
                st.error(str(error))
    if role in active_claims:
        context.caption(f"Current claim · {active_claims[role]}")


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

    specialists = report.get("specialist_findings", {})
    policy_findings = specialists.get("policy")
    if policy_findings:
        st.subheader("Policy findings")
        with st.container(border=True):
            policy_result = report.get("policy_result", {})
            active = policy_result.get("policy_active_on_incident_date")
            st.write(f"**Policy:** {policy_findings['policy_number']}")
            st.write(f"**Coverage result:** {readable(policy_result.get('coverage_result'))}")
            st.write(f"**Active on incident date:** {'Yes' if active is True else 'No' if active is False else 'Could not confirm'}")
            st.write(f"**Why:** {policy_result.get('reason', 'Policy details could not be checked.')}")
            st.write("**Rule applied:** " + (", ".join(policy_result.get("rule_ids", [])) or "No matching rule"))
            clauses = policy_findings["applicable_clauses"]
            st.markdown("**Policy clauses checked**")
            st.write(", ".join(clauses) if clauses else "No applicable clauses were identified.")
            exclusions = policy_findings["exclusions_checked"]
            if exclusions:
                st.markdown("**Exclusions checked**")
                st.write(", ".join(exclusions))
            if policy_findings["conflicts"]:
                st.warning(" ".join(policy_findings["conflicts"]))
            if policy_findings["missing_policy_sources"]:
                st.warning("Could not retrieve policy source: " + ", ".join(policy_findings["missing_policy_sources"]))
            source_list(policy_findings["citations"])

    evidence_findings = specialists.get("evidence")
    if evidence_findings:
        st.subheader("Evidence findings")
        with st.container(border=True):
            st.write("**What the evidence specialist checked:** " + evidence_findings["next_step"])
            for label, key in (("Evidence recorded as present", "present"),
                               ("Required evidence from the claim record", "missing"),
                               ("Conditional evidence", "conditional"),
                               ("Evidence described in procedures", "required_evidence")):
                st.markdown(f"**{label}**")
                items = evidence_findings[key]
                st.write(", ".join(item.replace("_", " ") for item in items) if items else "None recorded.")
            source_list(evidence_findings["citations"])
    with st.expander("Execution trace"):
        st.dataframe(report["trace"], hide_index=True, width="stretch")


def review_badge(review):
    if review:
        label, color = REVIEW_STATUS[review["status"]]
    else:
        label, color = "Open for assessment", "green"
    st.badge(label, color=color)


def decision_details(decision):
    if decision.get("reviewer_id"):
        st.caption(f"Reviewer · {decision['reviewer_id']}")
    if decision.get("reason"):
        st.write(decision["reason"])
    if decision.get("recommendation"):
        st.markdown("**Reviewer recommendation**")
        st.write(decision["recommendation"])
    if decision.get("missing_items"):
        st.markdown("**Requested information**")
        for item in decision["missing_items"]:
            st.write("• " + item.replace("_", " "))


def reset_claims(role):
    with st.popover("Reset claims", icon=":material/restart_alt:"):
        st.write("Start a fresh demo round. Current requests and decisions will be archived, "
                 "and every claim will be available for assessment again.")
        if st.button("Confirm reset", type="primary"):
            try:
                request("POST", "/claims/reset", role)
            except ApiError as error:
                st.error(str(error))
            else:
                st.session_state.pop("claim_workspace", None)
                st.session_state["claim_notice"] = "Claims reset. All claims are available again."
                st.rerun()


def claim_page(role):
    try:
        claims = request("GET", "/claims", role)["claims"]
    except ApiError as error:
        st.error(str(error))
        return

    notice = st.session_state.pop("claim_notice", None)
    if notice:
        st.success(notice)

    workspace = st.session_state.get("claim_workspace")
    if workspace:
        claim = next((item for item in claims if item["claim_id"] == workspace["claim_id"]), None)
        if claim:
            claim_detail_page(role, claim, workspace)
            return

    main, actions = st.columns([4, 1])
    with main:
        st.markdown('<div class="mailbox-label">Claims mailbox</div>', unsafe_allow_html=True)
        st.subheader("All claims")
    with actions:
        reset_claims(role)

    pending = sum(
        claim["review"] is not None and claim["review"]["status"] == "pending_human_review"
        for claim in claims
    )
    available = sum(claim["review"] is None for claim in claims)
    counts = st.columns(3)
    counts[0].metric("Available", available)
    counts[1].metric("Awaiting review", pending)
    counts[2].metric("Decided", len(claims) - available - pending)

    for start in range(0, len(claims), 3):
        for column, claim in zip(st.columns(3), claims[start:start + 3]):
            claim_id = claim["claim_id"]
            with column, st.container(border=True):
                review_badge(claim["review"])
                st.markdown(f"**{claim_id}**")
                st.write(readable(claim["damage_type"]))
                st.caption(f"{claim['policy_number']} · {claim['incident_date']}")
                label = "Open claim" if claim["review"] else "Open for assessment"
                if st.button(label, key=f"open_{claim_id}", width="stretch",
                             type="secondary" if claim["review"] else "primary"):
                    st.session_state["claim_workspace"] = {
                        "claim_id": claim_id, "submission_key": str(uuid4()),
                    }
                    st.session_state.setdefault("active_claims", {})[role] = claim_id
                    st.rerun()


def claim_detail_page(role, claim, workspace):
    left, right = st.columns([4, 1])
    if left.button("Back to all claims", icon=":material/arrow_back:"):
        st.session_state.pop("claim_workspace", None)
        st.rerun()
    right.button("Refresh status", icon=":material/refresh:")

    claim_id = claim["claim_id"]
    review = claim["review"]
    with st.container(border=True):
        review_badge(review)
        st.subheader(claim_id)
        st.write(claim["reported_description"])
        facts = st.columns(3)
        facts[0].metric("Recorded claim status", readable(claim["claim_status"]))
        facts[1].metric("Policy", claim["policy_number"])
        facts[2].metric("Incident date", claim["incident_date"])

    if review:
        with st.container(border=True):
            st.subheader("Human review")
            st.info("This claim has already been sent for review.")
            if review["reviewer_decision"]:
                st.markdown(f"**Decision · {DECISION_LABELS[review['reviewer_decision']['decision']]}**")
                decision_details(review["reviewer_decision"])
            else:
                st.write("Waiting for the reviewer to record a decision.")
            st.caption(f"Review ID · {review['review_id']}")
    elif st.button("Run preliminary assessment", type="primary", icon=":material/fact_check:"):
        workspace["report"] = run_assessment(claim_id, role)

    report = workspace.get("report")
    if report and "coverage_result" in report:
        show_assessment(report)

    actions = st.columns(2)
    if not review and actions[0].button("Send for human review", icon=":material/send:"):
        try:
            with st.spinner("Preparing review request…"):
                request("POST", f"/claims/{claim_id}/submit-for-review", role,
                        headers={"Idempotency-Key": workspace["submission_key"]})
            st.session_state["claim_notice"] = f"{claim_id} was sent for human review."
            st.rerun()
        except ApiError as error:
            st.error(str(error))

    if actions[1 if not review else 0].button("Find supporting excerpts", icon=":material/library_books:"):
        workspace.pop("research", None)
        try:
            workspace["research"] = request("POST", f"/claims/{claim_id}/evidence-research", role)
        except ApiError as error:
            st.error(str(error))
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
    review_id = st.session_state.get("open_review_id")
    if review_id:
        review_detail_page(role, review_id)
        return

    main, actions = st.columns([4, 1])
    with main:
        st.markdown('<div class="mailbox-label">Reviewer inbox</div>', unsafe_allow_html=True)
        st.subheader("Pending reviews")
    actions.button("Refresh queue", icon=":material/refresh:")
    try:
        pending = request("GET", "/reviews", role)["reviews"]
    except ApiError as error:
        st.error(str(error))
        return
    st.metric("Awaiting your decision", len(pending))
    if not pending:
        st.info("No claims are waiting for review. New submissions from the officer will appear here.",
                icon=":material/inbox:")
    for start in range(0, len(pending), 3):
        for column, review in zip(st.columns(3), pending[start:start + 3]):
            with column, st.container(border=True):
                review_badge(review)
                st.markdown(f"**{review['claim_id']}**")
                if st.button("Open for review", key=review["review_id"], width="stretch", type="primary"):
                    st.session_state["open_review_id"] = review["review_id"]
                    st.session_state.setdefault("active_claims", {})[role] = review["claim_id"]
                    st.rerun()


def review_detail_page(role, review_id):
    if st.button("Back to review queue", icon=":material/arrow_back:"):
        st.session_state.pop("open_review_id", None)
        st.rerun()

    try:
        review = request("GET", f"/reviews/{review_id}", role)
    except ApiError as error:
        st.info(str(error))
        return
    notice = st.session_state.pop("review_notice", None)
    if notice:
        st.success(notice)
    with st.container(border=True):
        review_badge(review)
        st.subheader(review["claim_id"])
        st.write(review["original_recommendation"])
        st.caption(f"Review ID · {review_id}")

    with st.expander("Read the submitted assessment", expanded=True):
        show_assessment(review["preliminary_report"])

    if review["status"] == "pending_human_review":
        decision_form(role, review_id)
    else:
        with st.container(border=True):
            st.subheader("Recorded decision")
            st.write(DECISION_LABELS[review["reviewer_decision"]["decision"]])
            decision_details(review["reviewer_decision"])

    with st.expander("Workflow checkpoint"):
        try:
            checkpoint = request("GET", f"/reviews/{review_id}/checkpoint", role)
            st.code(checkpoint["checkpoint_id"], language=None)
            st.write("Next step · " + (", ".join(checkpoint["next_steps"]) or "Finished"))
        except ApiError as error:
            st.info(str(error))

    with st.expander("Case audit"):
        try:
            audit = request("GET", f"/cases/{review['claim_id']}/audit", role)
            for event in reversed(audit["events"]):
                with st.container(border=True):
                    timestamp = datetime.fromisoformat(event["timestamp"]).strftime("%d %b %Y · %H:%M UTC")
                    st.markdown(f"**{readable(event['event'])}**")
                    st.caption(f"{timestamp} · {readable(event.get('new_status'))}")
                    decision_details(event)
        except ApiError as error:
            st.info(str(error))


def decision_form(role, review_id):
    st.subheader("Give a decision")
    decision = st.selectbox("Decision", list(DECISION_LABELS), format_func=DECISION_LABELS.get,
                            key=f"decision_{review_id}")
    with st.form(f"decision_form_{review_id}"):
        reviewer_id = st.text_input("Reviewer name or ID", value="demo-reviewer", max_chars=80)
        reason = st.text_area("Reason", max_chars=1000)
        recommendation = ""
        items = ""
        if decision == "override":
            recommendation = st.text_input("New recommendation", max_chars=1000)
        if decision == "request_more_information":
            items = st.text_area("Missing items, one per line",
                                 placeholder="Leave blank to use the missing items on the report.")
        if not st.form_submit_button("Record decision", type="primary", icon=":material/check_circle:"):
            return

    if not reviewer_id.strip():
        st.error("Enter your reviewer name or ID.")
        return
    if decision == "override" and (not recommendation.strip() or len(reason.strip()) < 10):
        st.error("Enter a new recommendation and a reason of at least 10 characters.")
        return
    body = {
        "decision": decision, "reviewer_id": reviewer_id.strip(),
        "reason": reason.strip() or None, "recommendation": recommendation.strip() or None,
        "missing_items": [line.strip() for line in items.splitlines() if line.strip()],
    }
    try:
        request("POST", f"/reviews/{review_id}/decision", role, body=body)
    except ApiError as error:
        st.error(str(error))
    else:
        st.session_state["review_notice"] = "Decision recorded. The officer can now see it on the claim."
        st.rerun()


def workspace_heading(title, description):
    st.markdown(
        f'<header class="workspace-heading"><h1>{title}</h1><p>{description}</p></header>',
        unsafe_allow_html=True,
    )


def login_page():
    with st.container(key="login_intro"):
        workspace_heading("Welcome to KnowledgeHub",
                          "Choose a demo account to open your motor claims workspace.")
    st.caption("Use the demo username and password shown on the account card.")
    for column, (role, account) in zip(st.columns(2), DEMO_ACCOUNTS.items()):
        username, password, description = account
        with column, st.form(f"login_{role}"):
            st.subheader("Claims officer" if role == "officer" else "Claims reviewer")
            st.write(description)
            entered_user = st.text_input("Username")
            entered_password = st.text_input("Password", type="password")
            st.caption(f"Demo username · `{username}`")
            st.caption(f"Demo password · `{password}`")
            if st.form_submit_button(f"Log in as {role}", type="primary", width="stretch"):
                if (entered_user.strip(), entered_password) == (username, password):
                    st.session_state["signed_in_role"] = role
                    st.rerun()
                else:
                    st.error("The username or password does not match this demo account.")


role = st.session_state.get("signed_in_role")
if role is None:
    login_page()
    st.stop()

with st.sidebar:
    st.title("KnowledgeHub")
    st.badge("Claims officer" if role == "officer" else "Claims reviewer", color="blue")
    workflow_page = "Claim assessment" if role == "officer" else "Human review"
    page = st.radio("Workspace", [workflow_page, "Knowledge Chat"])
    st.divider()
    if st.button("Log out", icon=":material/logout:", width="stretch"):
        st.session_state.clear()
        st.rerun()
    try:
        request("GET", "/health")
        st.success("Knowledge base ready", icon=":material/check_circle:")
    except ApiError as error:
        st.warning(str(error))
    st.caption("Fictional claims · local demo")

workspace_heading(page, PAGES[page])
{"Knowledge Chat": knowledge_chat_page, "Claim assessment": claim_page, "Human review": review_page}[page](role)
