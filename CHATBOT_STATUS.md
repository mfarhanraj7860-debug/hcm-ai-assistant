# HCM AI Assistant — Personal Capability Guide

## Short answer

This repository currently contains a **policy-question chatbot**, not yet a full HCM assistant. A signed-in user can ask a question about an active company policy, and the system searches approved policy content, generates a source-backed answer, keeps a provisional credit debit on success, and records audit events.

The project design also describes HR-data lookups, lead exports, approvals, notifications, and workflows. Those features are planned, but they are not implemented or reachable through the current chat screen.

## What happens when a user asks a policy question

```text
Browser chat
  -> Dashboard server
  -> FastAPI POST /chat/ask
  -> Verify bearer token with the HCM backend (/me)
  -> Check the user has permission to ask policy questions
  -> Classify the question and reject unsupported requests
  -> Run search_policies for that user's company
  -> Atomically debit the configured fixed price
  -> Search active policy chunks in PostgreSQL/pgvector
  -> Ask Gemini to write a short answer using only returned passages
  -> Return answer plus policy name, version, and page citations
  -> Refund the debit if search or answer generation fails
  -> Write request/tool/credit audit records
```

The chat route classifies wording but only executes the policy-search path. Other HCM intents receive an unsupported or clarification response.

## Components and their current role

| Component | Role | Current state |
|---|---|---|
| `dashboard/` | Login and chat interface | Working for policy chat |
| `app/api/chat.py` | Receives chat questions and invokes policy search | Working; policy-only |
| `app/auth/` | Sends the bearer token to the backend `/me` endpoint and uses the returned identity | Working |
| `app/auth/permissions.py` | Role-based access checks | Working for defined actions |
| `app/tools/search_policies.py` | Validates and searches active policies within the user's company | Working |
| `app/tools/get_policy_document.py` | Retrieves one original policy document | Implemented in the central tool runner, but not exposed by the chat route |
| `app/policies/` | Uploads, versions, activates, chunks, embeds, and searches policy files | Implemented |
| Gemini embedding and answer generation | Finds relevant passages and produces a constrained answer | Requires configured Gemini credentials and service availability |
| `app/credits/` | Resolves fixed prices, debits before execution, and refunds failures | Implemented for registered tools |
| `app/audit/` | Records sanitized request, tool, policy, and credit events in PostgreSQL | Implemented |
| PostgreSQL + pgvector | Stores policies, embeddings, files, and audit records | Required dependency |

## Supported user requests today

Examples that the current chat is designed to handle:

- “How many annual leaves do I receive?”
- “What does the remote-work policy say about eligibility?”
- “Which active policy covers parental leave?”

The answer is only considered valid when the active policy search returns supporting passages. If nothing supports the answer, the chatbot returns an “I don't know” style response rather than inventing an HR rule.

## Planned tools versus real availability

The agent instructions list ten tools. Only two are registered with an executable implementation in `app/tools/runner.py`.

| Tool | Intended purpose | Actual availability |
|---|---|---|
| `search_policies` | Find active policy text | Available |
| `get_policy_document` | Retrieve an original policy document | Available to the runner; not available from normal chat |
| `get_leave_balance` | Show the signed-in user's leave balance | Not implemented |
| `get_employee_profile` | Show the signed-in user's profile | Not implemented |
| `list_follow_up_leads` | List undecided follow-up leads | Not implemented |
| `create_export_job` | Create a CSV or Excel export | Not implemented |
| `get_export_status` | Check an export's progress/result | Not implemented |
| `start_policy_owner_workflow` | Start a policy-owner assignment | Not implemented |
| `request_approval` | Request human approval | Not implemented |
| `send_notification` | Notify a user | Not implemented |

The non-implemented tool files currently contain only a module docstring. Although they are named in the allowlist, the runner deliberately rejects them with `ToolUnavailableError` before permissions, credits, or backend execution.

## Follow-up-leads to Excel: current status

The requested journey below is **not available yet**:

```text
User: “Extract all follow-up leads and make an Excel file.”
  -> Identify the request as a lead export
  -> Read only leads that user's role and company may access
  -> Request human approval for the export
  -> Create an asynchronous export job
  -> Generate an .xlsx file
  -> Let the user check status and download the completed file
```

The project instructions correctly state that exports require human approval, but there is no implemented approval mechanism, lead-data connector, export-job storage, file generator, download endpoint, or chat routing for this process.

## What must be built before this can work

1. Define the HCM backend contract for “follow-up lead,” including the allowed filters and fields.
2. Implement `list_follow_up_leads` through the mock and real connectors, enforcing company and role boundaries.
3. Add explicit export permissions to `Action` and assign them to the appropriate roles.
4. Implement an approval request and persist approval state; do not generate an export before approval.
5. Implement durable export jobs with statuses such as `pending_approval`, `queued`, `processing`, `completed`, and `failed`.
6. Generate a real `.xlsx` file, store it outside the application container, and provide an expiring, authorized download link.
7. Implement `get_export_status`, including the approved requester's ability to retrieve the result.
8. Add request classification/routing so the chat can select the export flow instead of always running policy search.
9. Add automated tests for authorization, company isolation, approval gating, file contents, failed jobs, and audit/credit behavior.

## Security rules already reflected in the design

- Identity comes from a verified bearer token, not from user-entered text.
- Policy search scopes results to the verified user's company.
- Role checks are performed in code.
- Tool input ignores caller-supplied identity fields.
- Tool calls use a timeout and per-request call limit.
- Credit debits occur before billable work and are refunded on failure.
- Audit logging removes common secret/token fields before data is stored.

These controls are a useful base for future exports, but they do not by themselves authorize access to lead data or Excel files. Export authorization and download protection still need to be designed and implemented.

## Important limitation

`Agent.md` describes a future LangGraph-based multi-tool assistant. The checked-in runtime does not currently contain a LangGraph agent or generic tool-selection loop. In practical terms, the dashboard is a focused policy-search experience, even though the repository's documentation describes the larger target product.

## How to validate the available chatbot

From the project root, with Docker Compose available:

```bash
docker compose up -d --wait
docker compose exec agent python -m pytest -q
```

Then sign in to `http://127.0.0.1:8080/login` and ask a policy question about an uploaded, active policy. This verifies the working policy-chat path only; it does not verify lead exports or Excel creation.
