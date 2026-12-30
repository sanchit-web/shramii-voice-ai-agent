flowchart TD
    A[Customer / Call Simulation] --> B[FastAPI]
    B --> C[LangGraph Workflow]

    C --> D[Calling Agent]
    D --> E[Detail Extraction Agent]
    E --> F[RAG Agent]
    F --> G[Decision and Scheduling Agent]

    G --> H{Decision}
    H -->|Resolved| I[Finalize Response]
    H -->|Ambiguous / Urgent / Conflict| J[Human Handoff]

    D --> K[(PostgreSQL)]
    G --> K
    D --> L[(MongoDB)]
    E --> L
    G --> L

    C --> M[LangSmith Tracing]