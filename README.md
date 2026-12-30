# Shramii Voice AI Agent

An AI-powered voice agent for appliance repair appointment management. The system automates appointment confirmation, cancellation, rescheduling, customer detail collection, FAQ responses and technician scheduling through an AI-driven workflow.

## Key Features

- Automated outbound appointment confirmation workflow.
- Keypad-based confirmation, cancellation and rescheduling.
- Hindi and English customer message processing.
- Structured extraction of appliance issues, landmarks and preferred time slots.
- RAG-based FAQ and price-list responses.
- Human escalation for ambiguous, urgent and unsupported requests.
- Automatic waiting-list allocation when appointments are cancelled.
- Prevention of technician double-booking.
- Persistent call transcripts and agent decision logs.
- LangGraph orchestration and LangSmith observability.
- FastAPI backend with Docker deployment.

## Technology Stack

- **Backend:** Python, FastAPI
- **Agent Orchestration:** LangGraph
- **LLM Integration:** LangChain, Google Gemini
- **Retrieval:** RAG, pgvector
- **Relational Database:** PostgreSQL
- **Document Database:** MongoDB
- **ORM:** SQLAlchemy
- **Observability:** LangSmith
- **Containerization:** Docker, Docker Compose
- **Testing:** Pytest

## System Architecture

Customer / Call Simulation → FastAPI → LangGraph Workflow → Calling Agent → Detail Extraction Agent → RAG Agent → Decision and Scheduling Agent → Final Response or Human Handoff.

PostgreSQL stores operational and scheduling data. MongoDB stores transcripts, extracted details and agent decision logs. LangSmith tracks workflow executions.

## Project Structure

- `app/agents/` – Calling, detail extraction, RAG and decision agents.
- `app/api/` – FastAPI routes.
- `app/core/` – Application configuration.
- `app/database/` – Database connections and models.
- `app/graph/` – LangGraph state and workflow orchestration.
- `app/rag/` – Retrieval-augmented generation.
- `app/schemas/` – Pydantic schemas.
- `app/services/` – Business logic and persistence.
- `data/` – JSONL test samples.
- `docs/` – Integration design documentation.
- `scripts/` – Interactive call simulation.
- `tests/` – Automated tests.

## Setup Instructions

1. Clone the repository:
   `git clone https://github.com/sanchit-web/shramii-voice-ai-agent.git`

2. Enter the project directory:
   `cd shramii-voice-ai-agent`

3. Create and activate a virtual environment.

4. Install dependencies:
   `pip install -r requirements.txt`

5. Create a `.env` file using `.env.example` and configure the required database credentials, Gemini API key and LangSmith settings.

6. Start the application and databases:
   `docker compose up --build -d`

7. Access the application:
   - API: http://localhost:8001
   - Swagger UI: http://localhost:8001/docs
   - Health check: http://localhost:8001/health

## API Endpoints

**GET /health**

Checks application health.

**POST /api/v1/workflow/process**

Processes a customer interaction through the AI agent workflow.

## Text-Based Call Simulation

Run the interactive simulation:

`python scripts/simulate_call.py`

The interface supports appointment confirmation, cancellation, rescheduling, invalid keypad input, unanswered calls, customer messages and FAQ queries.

## Database Design

**PostgreSQL**

Stores customers, technicians, technician availability, visits, waiting-list entries, call responses and appointment schedules.

Database constraints prevent overlapping appointments for the same technician.

**MongoDB**

Stores call transcripts, extracted customer information and agent decision logs.

## Testing

Run the test suite:

`pytest -q`

Or execute tests inside Docker:

`docker compose exec api pytest -q`

Latest verified result: **62 tests passed.**

## Observability

LangSmith tracing is configured to monitor agent workflow execution, including successful and failed runs.

## Integration Design

Refer to `docs/integration_design.md` for API integration, database structure, webhook design, failure handling and scheduling safeguards.

## Implementation Scope

The current implementation provides a text-based simulation of the outbound calling workflow. Live telephony integration can be added through an external telephony provider.

## Repository

https://github.com/sanchit-web/shramii-voice-ai-agent