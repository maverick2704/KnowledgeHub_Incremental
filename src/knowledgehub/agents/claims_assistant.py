import json
import logging
import re
from time import perf_counter

from google import genai
from google.genai import types
from pydantic import ValidationError

from ..config.settings import get_setting
from ..services.observability import request_id_context
from ..services.reliability import call_gemini, gemini_http_options
from ..tools.claims import get_claim_details
from ..tools.estimates import calculate_repair_estimate
from ..tools.policy import lookup_policy_coverage
from ..tools.schemas import ClaimInput, CoverageInput, EstimateInput


logger = logging.getLogger("uvicorn.error.knowledgehub")
MAX_CALLS = 5
TOOLS = {
    "get_claim_details": (
        ClaimInput, get_claim_details,
        "Always start here. Look up the claim ID supplied by the user.",
    ),
    "lookup_policy_coverage": (
        CoverageInput, lookup_policy_coverage,
        "For coverage or a claim review, use the policy number, incident date and damage type from the claim lookup.",
    ),
    "calculate_repair_estimate": (
        EstimateInput, calculate_repair_estimate,
        "For an indicative estimate, use the damage type, vehicle type and severity from the claim lookup.",
    ),
}
INSTRUCTIONS = (
    "You are the KnowledgeHub claims assistant. Use only returned tool results. "
    "Use get_claim_details first. For a review or coverage request, check coverage. "
    "For an estimate request, use the repair estimate tool. Use the claim's stored "
    "arguments for later calls and report tool errors accurately. A stored damage "
    "amount and a calculated estimate are different figures. Clearly label the "
    "assessment preliminary and leave decisions to a human reviewer."
)


def make_declarations():
    return [
        types.FunctionDeclaration(
            name=name, description=description, parameters_json_schema=schema.model_json_schema(),
        )
        for name, (schema, _, description) in TOOLS.items()
    ]


def execute_tool(call, claim_id, claim):
    start = perf_counter()
    arguments = None
    if call.name not in TOOLS:
        return {"ok": False, "error_code": "UNKNOWN_TOOL"}
    schema, function, _ = TOOLS[call.name]
    try:
        arguments = schema.model_validate(call.args or {}).model_dump(mode="json")
    except ValidationError:
        result = {"ok": False, "error_code": "VALIDATION_ERROR"}
    else:
        if call.name == "get_claim_details":
            expected = {"claim_id": claim_id}
        else:
            expected = {field: claim[field] for field in arguments} if claim else None
        if arguments != expected:
            result = {"ok": False, "error_code": "CLAIM_ARGUMENT_MISMATCH",
                      "message": "Use the claim ID and fields from the claim lookup."}
        else:
            result = function(**arguments)
    logger.info(json.dumps({
        "request_id": request_id_context.get(),
        "tool": call.name,
        "arguments": arguments,
        "status": "ok" if result["ok"] else "error",
        "duration_ms": round((perf_counter() - start) * 1000, 2),
        "error_code": result.get("error_code"),
    }))
    return result


def run_claim_review(question, generate):
    claim_ids = set(re.findall(r"\bCLM-[0-9]+\b", question.upper()))
    if len(claim_ids) != 1:
        raise ValueError("Include exactly one claim ID, such as CLM-1004.")
    claim_id = claim_ids.pop()
    history = [types.Content(role="user", parts=[types.Part.from_text(text=question)])]
    results = []
    claim = None
    summary = None
    for turn in range(MAX_CALLS + 1):
        response = generate(history, first_turn=turn == 0)
        if not response.candidates or not response.candidates[0].content:
            break
        content = response.candidates[0].content
        calls = [part.function_call for part in content.parts or [] if part.function_call]
        if not calls:
            summary = (response.text or "").strip()
            break
        if len(results) + len(calls) > MAX_CALLS:
            break

        history.append(content)
        tool_parts = []
        for call in calls:
            result = execute_tool(call, claim_id, claim)
            results.append({"tool": call.name, "result": result})
            if call.name == "get_claim_details":
                if result.get("error_code") == "CLAIM_NOT_FOUND":
                    return {"claim_id": claim_id, "status": "claim_not_found",
                            "answer": result["message"], "tool_results": results}
                if result["ok"]:
                    claim = result["claim"]
            tool_parts.append(types.Part(function_response=types.FunctionResponse(
                name=call.name, id=call.id, response=result,
            )))
        history.append(types.Content(role="user", parts=tool_parts))

    if claim is None or not summary:
        return {"claim_id": claim_id, "status": "incomplete",
                "answer": "A preliminary assessment could not be generated.",
                "tool_results": results}
    return {"claim_id": claim_id, "status": "preliminary",
            "answer": f"Preliminary assessment. {summary}", "tool_results": results}


def review_claim(question):
    key = get_setting("GEMINI_API_KEY")
    model = get_setting("GEMINI_ANSWER_MODEL")
    declarations = make_declarations()
    with genai.Client(api_key=key, http_options=gemini_http_options()) as client:
        def generate(history, first_turn):
            config = types.GenerateContentConfig(
                system_instruction=INSTRUCTIONS,
                tools=[types.Tool(function_declarations=declarations)],
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            )
            if first_turn:
                config.tool_config = types.ToolConfig(
                    function_calling_config=types.FunctionCallingConfig(
                        mode="ANY", allowed_function_names=["get_claim_details"],
                    )
                )
            return call_gemini(client.models.generate_content, model=model, contents=history, config=config)

        return run_claim_review(question, generate)
