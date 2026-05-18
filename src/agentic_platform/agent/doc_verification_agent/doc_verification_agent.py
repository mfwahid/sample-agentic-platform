"""Document Verification Agent implementation using Strands."""

import logging
from typing import AsyncGenerator

from strands import Agent
from strands.models.litellm import OpenAIModel

from agentic_platform.core.models.api_models import AgenticRequest, AgenticResponse
from agentic_platform.core.models.memory_models import Message, TextContent
from agentic_platform.core.models.streaming_models import StreamEvent
from agentic_platform.core.converter.strands_converters import StrandsStreamingConverter
from agentic_platform.core.client.llm_gateway.llm_gateway_client import LLMGatewayClient, LiteLLMClientInfo
from agentic_platform.core.models.model_config import SONNET_LITELLM_MODEL_ID
from agentic_platform.agent.doc_verification_agent.doc_verification_prompt import DocVerificationPrompt
from agentic_platform.agent.doc_verification_agent.tool.verification_tools import (
    check_document_integrity,
    check_document_quality,
    check_document_clarity,
    check_document_cleanliness,
)

logger = logging.getLogger(__name__)


class DocVerificationAgent:
    """Document Verification Agent using Strands framework with verification tools."""

    def __init__(self):
        """Initialize the document verification agent."""

        litellm_info: LiteLLMClientInfo = LLMGatewayClient.get_client_info()

        self.model = OpenAIModel(
            model_id=SONNET_LITELLM_MODEL_ID,
            client_args={
                "api_key": litellm_info.api_key,
                "base_url": litellm_info.api_endpoint,
                "timeout": 30
            }
        )

        self.prompt = DocVerificationPrompt()
        self.tools = [
            check_document_integrity,
            check_document_quality,
            check_document_clarity,
            check_document_cleanliness,
        ]

    def _create_agent(self) -> Agent:
        """Create a fresh Strands Agent instance to avoid state leakage between requests."""
        return Agent(
            model=self.model,
            system_prompt=self.prompt.system_prompt,
            tools=self.tools,
        )

    def invoke(self, request: AgenticRequest) -> AgenticResponse:
        """Invoke the Strands agent synchronously."""

        text_content = request.message.get_text_content()
        agent = self._create_agent()
        result = agent(text_content.text)

        response_message = Message(
            role="assistant",
            content=[TextContent(text=str(result))]
        )

        return AgenticResponse(
            message=response_message,
            session_id=request.session_id,
            metadata={
                "agent_type": "doc_verification_agent",
                "verification_performed": True
            }
        )

    async def invoke_stream(self, request: AgenticRequest) -> AsyncGenerator[StreamEvent, None]:
        """Invoke the Strands agent with streaming support using async iterator."""
        converter = StrandsStreamingConverter(request.session_id)
        text_content = request.message.get_text_content()

        try:
            agent = self._create_agent()
            async for event in agent.stream_async(text_content.text):
                platform_events = converter.convert_chunks_to_events(event)

                for platform_event in platform_events:
                    yield platform_event

        except Exception as e:
            logger.error(f"Error in streaming: {e}")
            from agentic_platform.core.models.streaming_models import ErrorEvent
            error_event = ErrorEvent(
                session_id=request.session_id,
                error=str(e)
            )
            yield error_event
