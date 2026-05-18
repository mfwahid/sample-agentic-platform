"""FastAPI server for the Credit Bureau Agent.

This agent provides autonomous credit bureau operations for Indian lending solutions.
It can be invoked by loan origination systems, underwriting engines, or directly
by loan officers to pull and analyze credit reports.

Endpoints:
- POST /invocations — Standard AgentCore-compatible invocation
- POST /invoke — Alias for /invocations
- POST /stream — Server-Sent Events streaming response
- GET /health — Health check for Kubernetes probes
- GET /ping — Health check alias
"""

import json
import logging
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
import uvicorn

from agentic_platform.core.middleware.configure_middleware import configuration_server_middleware
from agentic_platform.core.models.api_models import AgenticRequest, AgenticResponse
from agentic_platform.core.decorator.api_error_decorator import handle_exceptions
from agentic_platform.agent.credit_bureau_agent.controller import credit_bureau_controller

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Credit Bureau Agent",
    description=(
        "Autonomous AI agent for pulling and analyzing credit reports from "
        "Indian credit bureaus (CIBIL, Experian, CRIF High Mark, Equifax India). "
        "Designed for integration with lending platforms and loan origination systems."
    ),
    version="1.0.0",
)

# Configure middleware (authentication, telemetry, request context)
configuration_server_middleware(app, path_prefix="/api/credit-bureau")


@app.post("/invocations", response_model=AgenticResponse)
@app.post("/invoke", response_model=AgenticResponse)
@handle_exceptions(status_code=500, error_prefix="Credit Bureau Agent API Error")
async def invoke(request: AgenticRequest) -> AgenticResponse:
    """
    Invoke the Credit Bureau Agent.
    
    Send a natural language request or structured query to pull credit reports
    and receive a lending assessment.
    
    Example request body:
    ```json
    {
        "message": {
            "role": "user",
            "content": [{"type": "text", "text": "Pull CIBIL report for Rajesh Kumar, PAN: ABCDE1234F, DOB: 1985-03-15"}]
        },
        "session_id": "loan-app-12345",
        "context": {
            "applicant": {"name": "Rajesh Kumar", "pan": "ABCDE1234F"},
            "loan_parameters": {"amount": 500000, "type": "PERSONAL_LOAN", "tenure": 36}
        }
    }
    ```
    """
    return await credit_bureau_controller.invoke(request)


@app.post("/stream")
@handle_exceptions(status_code=500, error_prefix="Credit Bureau Agent Streaming API Error")
async def stream(request: AgenticRequest) -> StreamingResponse:
    """
    Stream responses from the Credit Bureau Agent using Server-Sent Events.
    
    Useful for real-time dashboards in lending operations where you want
    to show progress as the agent pulls from multiple bureaus sequentially.
    """
    async def event_generator():
        """Convert StreamEvent objects to SSE format."""
        try:
            async for stream_event in credit_bureau_controller.create_stream(request):
                event_data = stream_event.model_dump(mode='json')
                event_type = stream_event.type.value
                sse_line = f"event: {event_type}\ndata: {json.dumps(event_data)}\n\n"
                yield sse_line
        except Exception as e:
            logger.error(f"Error in Credit Bureau Agent streaming: {e}")
            error_data = {
                "type": "error",
                "session_id": request.session_id,
                "error": str(e)
            }
            yield f"event: error\ndata: {json.dumps(error_data)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Content-Type": "text/event-stream",
        }
    )


@app.get("/health")
@app.get("/ping")
async def health() -> dict[str, str]:
    """
    Health check endpoint for Kubernetes probes and load balancers.
    
    Returns:
        Health status of the Credit Bureau Agent service.
    """
    return {"status": "healthy", "agent": "credit_bureau_agent"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)  # nosec B104 - Binding to all interfaces within container is intended
