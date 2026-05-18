"""Controller for handling Credit Bureau Agent requests.

This controller mediates between the FastAPI server and the agent implementation.
It handles request validation, agent invocation, and response formatting.
"""

import logging
from typing import AsyncGenerator

from agentic_platform.core.models.api_models import AgenticRequest, AgenticResponse
from agentic_platform.core.models.streaming_models import StreamEvent
from agentic_platform.agent.credit_bureau_agent.agent.credit_bureau_agent import CreditBureauAgent

logger = logging.getLogger(__name__)

# Module-level agent instance (singleton pattern)
agent = CreditBureauAgent()


async def invoke(request: AgenticRequest) -> AgenticResponse:
    """Invoke the Credit Bureau Agent with a standard (non-streaming) response.
    
    Args:
        request: AgenticRequest containing the credit assessment query.
                 The message should contain applicant details or a natural
                 language request for credit assessment.
                 
                 Optionally, request.context can contain structured data:
                 - context.applicant: {name, pan, dob, ...}
                 - context.loan_parameters: {amount, type, tenure, ...}
    
    Returns:
        AgenticResponse with the credit assessment and lending recommendation.
    
    Raises:
        ValueError: If streaming is requested on this endpoint.
    """
    if request.stream:
        raise ValueError("Streaming requests should use the /stream endpoint")
    
    logger.info(f"Credit Bureau Agent invocation. Session: {request.session_id}")
    return agent.invoke(request)


async def create_stream(request: AgenticRequest) -> AsyncGenerator[StreamEvent, None]:
    """Create a streaming response from the Credit Bureau Agent.
    
    Useful for real-time lending operation dashboards that want to show
    the agent's progress as it pulls from multiple bureaus.
    
    Args:
        request: AgenticRequest with the credit assessment query.
        
    Yields:
        StreamEvent objects as the agent processes the request.
    """
    logger.info(f"Credit Bureau Agent streaming invocation. Session: {request.session_id}")
    async for stream_event in agent.invoke_stream(request):
        yield stream_event
