# Feature Specification: Agent-Powered Chatbot with Tool Access

**Feature Branch**: `003-agent-sdk-mcp`
**Created**: 2026-03-07
**Status**: Draft
**Input**: User description: "Replace the simple anthropic.AsyncAnthropic llm instant for a Claude Agent SDK agent according to the app-features.md. Add to it all mcp servers in .mcp.json as well as the company_data skill so it can use them to answer questions."

## Clarifications

### Session 2026-03-07

- Q: Which Agent SDK integration pattern should be used? → A: `claude_agent_sdk.query()` with `async for` streaming via AgentStream events
- Q: Which MCP servers from `.mcp.json` should be loaded? → A: Only the 3 domain-relevant servers: eodhd, ms365, mssql
- Q: How should the 4 streaming event types be rendered in Chainlit? → A: `cl.Step` per event type (thinking, tool-call, tool-result) + `cl.Message` for the final answer
- Q: Should extended thinking be enabled, and with what budget? → A: Extended thinking enabled with `budget_tokens` ≤ 8 000
- Q: How should the skill-creator be integrated? → A: Skill-creator is out of scope; `company_data` skill content is injected into the agent system prompt at startup

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Ask Questions Backed by Live Data (Priority: P1)

A user opens the chatbot and asks a question that requires real-world data — such as the current stock price of a company, recent news about a business, or the latest order history for a customer. Instead of receiving a generic response, the chatbot autonomously retrieves the required data from the appropriate connected data source and delivers a specific, accurate, grounded answer.

**Why this priority**: This is the core value of the feature. Without the ability to fetch real data, the chatbot remains a generic assistant with no domain-specific value. Every other story depends on this foundational capability.

**Independent Test**: Can be fully tested by asking "What is the current share price of Apple?" and verifying that the chatbot returns a specific, sourced price rather than a generic disclaimer.

**Acceptance Scenarios**:

1. **Given** the chatbot is running and a user asks "What were the latest earnings for Microsoft?", **When** the message is submitted, **Then** the chatbot retrieves recent earnings data and returns a specific answer referencing the data, within 30 seconds.
2. **Given** the chatbot is running and a user asks "Show me recent orders for Acme Corp from our system", **When** the message is submitted, **Then** the chatbot queries the internal order database and returns a summary of Acme Corp's recent orders.
3. **Given** the chatbot is running and a user asks "Find emails from john@example.com", **When** the message is submitted, **Then** the chatbot searches the connected email system and returns a summary of correspondence with that contact.

---

### User Story 2 — Transparent Streaming of Thinking, Tool Calls, and Results (Priority: P2)

As the chatbot processes a question, the user can observe every stage of the response in the chat stream: the chatbot's internal reasoning ("Thinking…"), each tool invocation (which source is being queried and with what parameters), and each tool result — before seeing the final composed answer. Each event type is rendered as a distinct, collapsible `cl.Step` block in the Chainlit UI, with the final answer delivered as a `cl.Message`.

**Why this priority**: Multi-source data retrieval can take several seconds. Without transparency, users may assume the chatbot is stuck. Streaming each distinct event as it occurs — reasoning, tool call, result, answer — builds trust, aids debugging, and reduces abandonment.

**Independent Test**: Can be tested by asking a data-intensive question and confirming that at minimum a thinking step, a named tool-call step, a tool-result step, and the final text message each appear separately and in order in the chat stream.

**Acceptance Scenarios**:

1. **Given** a user submits a question requiring data retrieval, **When** the chatbot begins reasoning, **Then** a thinking `cl.Step` block appears in the chat stream before any tool is called.
2. **Given** the chatbot decides to call a tool, **When** the tool invocation begins, **Then** the name of the tool and a summary of its inputs are shown in a tool-call `cl.Step` block.
3. **Given** a tool call completes, **When** the result is received, **Then** the outcome (or a plain-language summary of it) is shown in a tool-result `cl.Step` block before the chatbot begins composing the final answer.
4. **Given** a data source is slow to respond, **When** retrieval takes more than 5 seconds, **Then** the user continues to see the in-progress tool-call step rather than a blank screen.
5. **Given** a tool call returns an error, **When** the error is received, **Then** the stream shows a clear error indicator for that tool step, and the chatbot continues to compose a best-effort answer from any successful steps.

---

### Edge Cases

- What happens when a connected data source is unavailable or returns an error? The chatbot must acknowledge the failure gracefully and provide a partial answer from sources that did respond.
- What happens when the user's question cannot be answered by any connected source? The chatbot must be honest that it does not have the data, rather than hallucinating an answer.
- What happens if the user's question is ambiguous about which data source to use (e.g., "Tell me about Acme" could mean financial data, emails, or orders)? The chatbot should either ask a clarifying question or attempt all relevant sources.
- What happens when a data retrieval step takes longer than the timeout threshold? The chatbot must surface a meaningful timeout message rather than hanging indefinitely.
- What happens when the chatbot has no tools configured for a particular question type? The response must fall back gracefully to general knowledge with a clear indication that no live data was retrieved.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The chatbot MUST be capable of retrieving live financial and company data (news, stock prices, fundamentals, earnings) in response to user questions, using the eodhd MCP server.
- **FR-002**: The chatbot MUST be capable of searching and summarizing email correspondence from the connected email system in response to user questions, using the ms365 MCP server.
- **FR-003**: The chatbot MUST be capable of querying the internal order/CRM database in response to user questions about customer order history, using the mssql MCP server.
- **FR-004**: The chatbot MUST stream four distinct event types to the user as they are produced: (1) a thinking `cl.Step` block for reasoning tokens before tool calls begin, (2) a tool-call `cl.Step` block showing the tool name and inputs when a tool is called, (3) a tool-result `cl.Step` block showing the outcome when a tool completes, and (4) a `cl.Message` for the final composed answer.
- **FR-005**: The chatbot MUST return a meaningful, plain-language error message when a data source is unavailable, without exposing raw technical errors to the user.
- **FR-006**: The chatbot MUST maintain per-session conversation history so that follow-up questions are answered in context.
- **FR-007**: The chatbot MUST NOT perform any write operations against the order/CRM database; all database access is read-only.
- **FR-008**: The chatbot MUST NOT send emails or perform any write operations against the email system; all email access is read-only.
- **FR-009**: The chatbot MUST complete tool-backed responses within 60 seconds; if the threshold is exceeded, the user receives a timeout message.
- **FR-010**: The chatbot MUST handle cases where no connected tool can answer the question by providing a transparent, honest response based on general knowledge.
- **FR-011**: The agent MUST be implemented using `claude_agent_sdk.query()` (async AgentStream pattern), replacing the existing `anthropic.AsyncAnthropic` direct call.
- **FR-012**: The agent MUST load the `company_data` skill content into its system prompt at startup to guide financial and company data retrieval behaviour.

### Key Entities

- **Session**: An isolated conversation context per browser tab, holding message history and configuration for a single user visit.
- **Tool Call**: An invocation of a connected data source (financial data, email, order database) triggered autonomously by the chatbot during response generation.
- **Data Source**: An external system connected to the chatbot via MCP server (eodhd for financial data, ms365 for email, mssql for order/CRM database) that can be queried to answer user questions.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Users can ask questions backed by live data and receive grounded, source-attributed answers in under 30 seconds for typical queries.
- **SC-002**: At least 3 distinct data domains (financial data via eodhd, email correspondence via ms365, order history via mssql) are accessible through a single conversational interface without switching tools.
- **SC-003**: 100% of data retrieval errors result in a user-visible, plain-language message — no raw errors or silent failures.
- **SC-004**: For any response involving tool use, at least one stream event (thinking step, tool-call step, tool-result step, or final message) appears within 3 seconds of submission — users are never left with a blank screen for more than 3 seconds.
- **SC-005**: Session isolation is maintained: no data or context leaks between separate browser tabs or user sessions.

## Constraints & Tradeoffs

- **CT-001**: The agent uses `claude_agent_sdk.query()` with async AgentStream events; no fallback to raw `anthropic.AsyncAnthropic` direct calls.
- **CT-002**: Only the three MCP servers directly serving the defined data domains are loaded (eodhd, ms365, mssql). Other servers in `.mcp.json` (atlassian, playwright, context7, etc.) are excluded to keep the tool namespace focused and agent startup fast.
- **CT-003**: Extended thinking is DISABLED. The Agent SDK does not emit `StreamEvent` messages when `max_thinking_tokens` is set, which would silently break streaming (FR-004, SC-004). Streaming correctness takes precedence. See research.md Decision 2.
- **CT-004**: Skill-creator capability is out of scope for this feature. The `company_data` skill is the only skill injected, covering financial and company data retrieval guidance.

## Assumptions

- The connected data sources (eodhd financial data service, ms365 email system, mssql order/CRM database) are already accessible and configured; this feature assumes working credentials and connectivity for all three.
- The `company_data` skill definition exists and is accessible at its standard path within the project.
- Read-only access to the email system and order/CRM database is enforced at the connection/permission level, not solely by the chatbot's instructions.
- The chatbot interface continues to support streaming, so `cl.Step` and `cl.Message` events can be displayed in real time.
- All existing chatbot features (session isolation, message validation, character warnings, error handling) continue to function as specified in the chatbot foundation feature (002).
