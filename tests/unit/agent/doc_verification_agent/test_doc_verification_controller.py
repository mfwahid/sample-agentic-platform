"""Tests for doc_verification_controller.py

Tests the controller module with mocked agent instance.
"""
import os
import pytest
from unittest.mock import patch, MagicMock, AsyncMock

from agentic_platform.core.models.api_models import AgenticRequest, AgenticResponse
from agentic_platform.core.models.memory_models import Message, TextContent
from agentic_platform.core.models.streaming_models import StreamEvent

# Set env var before importing controller (DocVerificationAgent init needs it)
os.environ.setdefault('LITELLM_KEY', 'test-key')


class TestDocVerificationController:
    """Tests for the doc_verification_controller module."""

    @pytest.fixture
    def mock_controller(self):
        """Import controller with mocked agent to avoid real LLM connections."""
        with patch(
            'agentic_platform.agent.doc_verification_agent.doc_verification_agent.LLMGatewayClient'
        ) as mock_gateway, patch(
            'agentic_platform.agent.doc_verification_agent.doc_verification_agent.OpenAIModel'
        ), patch(
            'agentic_platform.agent.doc_verification_agent.doc_verification_agent.Agent'
        ):
            from agentic_platform.core.models.llm_models import LiteLLMClientInfo
            mock_gateway.get_client_info.return_value = LiteLLMClientInfo(
                api_key="test-key", api_endpoint="http://localhost:4000"
            )
            import importlib
            import agentic_platform.agent.doc_verification_agent.doc_verification_controller as ctrl
            importlib.reload(ctrl)
            yield ctrl

    @pytest.mark.asyncio
    async def test_invoke_calls_agent_and_returns_response(self, mock_controller):
        """Test that invoke() calls agent.invoke and returns the response."""
        expected_response = AgenticResponse(
            session_id="test-session",
            message=Message.from_text("assistant", "Document verified successfully"),
            metadata={"agent_type": "doc_verification_agent"}
        )
        mock_controller.agent.invoke = MagicMock(return_value=expected_response)

        request = AgenticRequest.from_text("Verify this document", session_id="test-session")
        response = await mock_controller.invoke(request)

        mock_controller.agent.invoke.assert_called_once_with(request)
        assert response == expected_response
        assert response.session_id == "test-session"
        assert response.text == "Document verified successfully"

    @pytest.mark.asyncio
    async def test_invoke_raises_valueerror_for_stream_request(self, mock_controller):
        """Test that invoke() raises ValueError when request.stream is True."""
        request = AgenticRequest.from_text("Verify", session_id="s1")
        request.stream = True

        with pytest.raises(ValueError, match="Streaming requests should use the /stream endpoint"):
            await mock_controller.invoke(request)

    @pytest.mark.asyncio
    async def test_create_stream_yields_events(self, mock_controller):
        """Test that create_stream() yields events from agent.invoke_stream()."""
        # Create mock stream events
        mock_event_1 = MagicMock(spec=StreamEvent)
        mock_event_2 = MagicMock(spec=StreamEvent)

        async def mock_stream(request):
            yield mock_event_1
            yield mock_event_2

        mock_controller.agent.invoke_stream = mock_stream

        request = AgenticRequest.from_text("Verify doc", session_id="stream-session")
        request.stream = True

        events = []
        async for event in mock_controller.create_stream(request):
            events.append(event)

        assert len(events) == 2
        assert events[0] == mock_event_1
        assert events[1] == mock_event_2
