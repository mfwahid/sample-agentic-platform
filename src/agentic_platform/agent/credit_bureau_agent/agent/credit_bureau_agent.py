"""Credit Bureau Agent implementation using Strands.

This agent autonomously pulls credit reports from Indian credit bureaus
and provides lending assessments. It can be invoked by lending platforms
for automated credit decisioning.
"""

import json
import logging
from typing import AsyncGenerator

from strands import Agent
from strands.models.litellm import OpenAIModel

from agentic_platform.core.models.model_config import SONNET_LITELLM_MODEL_ID
from agentic_platform.core.models.api_models import AgenticRequest, AgenticResponse
from agentic_platform.core.models.memory_models import Message, TextContent
from agentic_platform.core.models.streaming_models import StreamEvent
from agentic_platform.core.client.llm_gateway.llm_gateway_client import LLMGatewayClient, LiteLLMClientInfo
from agentic_platform.agent.credit_bureau_agent.prompt.credit_bureau_prompt import SYSTEM_PROMPT
from agentic_platform.agent.credit_bureau_agent.tool.credit_bureau_tools import (
    pull_credit_report,
    get_credit_score_interpretation,
    check_lending_eligibility,
)

logger = logging.getLogger(__name__)


class CreditBureauAgent:
    """Autonomous Credit Bureau Agent for Indian lending solutions.
    
    This agent can:
    - Pull credit reports from CIBIL, Experian, CRIF High Mark, and Equifax India
    - Interpret credit scores with lending context
    - Assess loan eligibility using FOIR and bureau data
    - Provide consolidated multi-bureau risk assessment
    
    It operates as an autonomous agent that lending platforms can invoke
    for end-to-end credit assessment workflows.
    """

    def __init__(self):
        """Initialize the Credit Bureau Agent with Strands framework."""
        logger.info("Initializing Credit Bureau Agent...")
        
        # Get LiteLLM proxy configuration
        litellm_info: LiteLLMClientInfo = LLMGatewayClient.get_client_info()

        # Configure the model via LiteLLM proxy
        self.model = OpenAIModel(
            model_id=SONNET_LITELLM_MODEL_ID,
            client_args={
                "api_key": litellm_info.api_key,
                "base_url": litellm_info.api_endpoint,
                "timeout": 60  # Credit pulls may take longer
            }
        )

        # Initialize the Strands agent with credit bureau tools
        self.agent = Agent(
            model=self.model,
            system_prompt=SYSTEM_PROMPT,
            tools=[
                pull_credit_report,
                get_credit_score_interpretation,
                check_lending_eligibility,
            ]
        )
        
        logger.info("Credit Bureau Agent initialized successfully.")

    def invoke(self, request: AgenticRequest) -> AgenticResponse:
        """Invoke the Credit Bureau Agent synchronously.
        
        The agent will:
        1. Parse the lending request
        2. Pull credit reports from relevant bureaus
        3. Analyze scores, payment history, and risk flags
        4. Provide a consolidated lending recommendation
        
        Args:
            request: AgenticRequest with the credit assessment query
            
        Returns:
            AgenticResponse with the credit assessment and recommendation
        """
        logger.info(f"Credit Bureau Agent invoked. Session: {request.session_id}")
        
        text_content = request.message.get_text_content()
        user_text = text_content.text
        
        # Enrich the request with context if available
        enriched_prompt = user_text
        if request.context:
            # Lending platforms may pass structured context
            if "applicant" in request.context:
                enriched_prompt += f"\n\nApplicant Context: {json.dumps(request.context['applicant'])}"
            if "loan_parameters" in request.context:
                enriched_prompt += f"\n\nLoan Parameters: {json.dumps(request.context['loan_parameters'])}"
        
        # Invoke the Strands agent
        result = self.agent(enriched_prompt)
        
        # Build response
        response_message = Message(
            role="assistant",
            content=[TextContent(text=str(result))]
        )
        
        return AgenticResponse(
            message=response_message,
            session_id=request.session_id,
            metadata={
                "agent_type": "credit_bureau_agent",
                "tools_available": [
                    "pull_credit_report",
                    "get_credit_score_interpretation", 
                    "check_lending_eligibility"
                ],
            }
        )

    async def invoke_stream(self, request: AgenticRequest) -> AsyncGenerator[StreamEvent, None]:
        """Invoke the Credit Bureau Agent with streaming support.
        
        Streams the agent's reasoning and results as they are generated.
        Useful for real-time dashboards in lending operations.
        
        Args:
            request: AgenticRequest with the credit assessment query
            
        Yields:
            StreamEvent objects as the agent processes the request
        """
        from agentic_platform.agent.credit_bureau_agent.streaming.strands_converter import CreditBureauStreamingConverter
        
        converter = CreditBureauStreamingConverter(request.session_id)
        text_content = request.message.get_text_content()
        
        enriched_prompt = text_content.text
        if request.context:
            if "applicant" in request.context:
                enriched_prompt += f"\n\nApplicant Context: {json.dumps(request.context['applicant'])}"
            if "loan_parameters" in request.context:
                enriched_prompt += f"\n\nLoan Parameters: {json.dumps(request.context['loan_parameters'])}"
        
        try:
            async for event in self.agent.stream_async(enriched_prompt):
                platform_events = converter.convert_chunks_to_events(event)
                for platform_event in platform_events:
                    yield platform_event
        except Exception as e:
            logger.error(f"Error in Credit Bureau Agent streaming: {e}")
            from agentic_platform.core.models.streaming_models import ErrorEvent
            yield ErrorEvent(
                session_id=request.session_id,
                error=str(e)
            )
