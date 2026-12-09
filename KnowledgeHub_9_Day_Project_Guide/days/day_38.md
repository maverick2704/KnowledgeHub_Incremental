# Day 38 — MCP Server, MCP Client and Evidence Research

**Business objective:** Make approved KnowledgeHub capabilities discoverable and reusable by another internal assistant without duplicating business logic.

## MCP tools to expose
1. `get_claim_details(claim_id: str)`
2. `lookup_policy_coverage(policy_number: str, incident_date: str, damage_type: str)`
3. `search_knowledge(query: str, source_types: list[str] | None = None, top_k: int = 5)`

Each tool must have a precise description, typed schema, structured result and stable errors. All must call the existing Python service functions from earlier days.

## Tasks
1. Build an MCP server using a supported Python MCP/FastMCP SDK; pin and document version.
2. Register the three tools with input validation and role checks.
3. Build a separate MCP client process.
4. Client lists available tools and prints name, description and input schema.
5. Invoke `get_claim_details` for CLM-1004 and `search_knowledge` for “documents required before surveyor inspection”.
6. Show structured results and citations.
7. Connect one LangGraph node to at least one MCP tool through the client/adapter, or clearly demonstrate the integration boundary.

## Bounded research workflow
Input: claim ID. Steps: retrieve claim details; search at most five passages; check policy coverage; produce a concise evidence summary with citations. Stop after at most five tool invocations. Record which source supports each factual statement. No arbitrary web browsing.

**Acceptance:** client discovers all three tools; MCP results match direct service results; invalid arguments return structured errors; access controls apply; workflow respects call limit; conclusions have evidence references.

**Demo:** start server and client separately, list tools, invoke two tools, then run bounded research and show citations and invocation count.

**Deliverables:** MCP server/client, tool schemas, integration adapter, bounded research flow and tests.
