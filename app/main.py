
import os

from app.core.config import get_settings

settings = get_settings()

# Configure LangSmith tracing before importing the workflow.
if settings.langsmith_tracing and settings.langsmith_api_key:
    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
    os.environ["LANGSMITH_ENDPOINT"] = (
        "https://aws.api.smith.langchain.com"
    )

from fastapi import FastAPI
from app.api.routes import router


app = FastAPI(
    title="Shramii Voice AI Agent",
    description="AI-powered appliance repair appointment management system.",
    version="1.0.0",
)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "service": "Shramii Voice AI Agent",
    }


app.include_router(router)
