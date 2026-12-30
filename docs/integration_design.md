# Shramii Voice AI Agent — Integration Design

## 1. System Architecture

The system uses FastAPI as the application interface and LangGraph to orchestrate the Calling, Detail Extraction, RAG, Decision and Human Handoff agents.

**Workflow:** Customer Call → FastAPI → LangGraph → Calling Agent → Detail Extraction → RAG (when required) → Decision Agent → PostgreSQL / MongoDB → Final Response or Human Handoff.

## 2. API Integration

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | API health check |
| POST | `/api/v1/workflow/process` | Process customer call or message |

The workflow endpoint accepts customer ID, visit ID, call input, customer message and optional transcript. It validates the request, invokes LangGraph and returns the workflow status, final response and escalation information.

## 3. Database Integration

**PostgreSQL — Structured operational data**

- Customers and Do Not Call preferences
- Technicians and availability
- Visits and appointment schedules
- Waiting-list entries
- Call responses

A PostgreSQL exclusion constraint prevents overlapping appointments for the same technician.

**MongoDB — Conversation and agent records**

- Call transcripts
- Extracted appointment details
- Agent decisions and human escalation logs

## 4. Webhook and External Integration Design

An external telephony provider can initiate outbound calls and send call-status or keypad-response webhooks to the FastAPI application.

The webhook handler forwards validated call information to the workflow endpoint. The workflow processes customer responses and returns confirmation, cancellation, rescheduling or escalation results.

Telephony integration is an extension point; the current assignment supports text-based call simulation without requiring a live telephony provider.

## 5. Failure Handling and Human Escalation

- Invalid API input: return HTTP 422.
- Workflow execution failure: return HTTP 500 and log the exception.
- MongoDB persistence failure: log the failure without discarding an already completed workflow response.
- No answer: record the outcome without falsely confirming an appointment.
- Invalid keypad input: record the response and request a retry.
- Ambiguous requests, booking conflicts, urgent safety issues and unknown repair prices: escalate to a human.
- Do Not Call requests: update the customer's suppression preference and prevent future outbound calls.

## 6. Scheduling and Decision Safety

The Decision Agent checks technician availability and existing appointments before assigning a visit. Freed appointment slots can be offered to eligible waiting-list customers.

PostgreSQL enforces the no-overlapping-technician-slot constraint, providing a database-level safeguard against double booking.

Every scheduling or escalation decision includes a reason for auditability.

## 7. Integration Summary

FastAPI connects external requests to the LangGraph workflow. PostgreSQL stores operational records, MongoDB stores conversation and decision records, and LangSmith provides workflow tracing and debugging. Human handoff handles cases that cannot safely be resolved automatically.