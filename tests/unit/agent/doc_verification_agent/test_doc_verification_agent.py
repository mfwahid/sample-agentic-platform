"""Tests for doc_verification_agent.py

Tests the DocVerificationAgent class with mocked external dependencies.
"""
import pytest
from unittest.mock import patch, MagicMock

from agentic_platform.core.models.api_models import AgenticRequest, AgenticResponse
from agentic_platform.core.models.streaming_models import TextDeltaEvent, ErrorEvent
from agentic_platform.core.models.llm_models import LiteLLMClientInfo


# Common patches needed for all tests that import/instantiate DocVerificationAgent
AGENT_MODULE = 'agentic_platform.agent.doc_verification_agent.doc_verification_agent'


class TestDocVerificationAgent:
    """Tests for DocVerificationAgent."""

    @pytest.fixture
    def mock_litellm_info(self):
        """Create mock LiteLLMClientInfo."""
        return LiteLLMClientInfo(
            api_key="test-api-key",
            api_endpoint="http://localhost:4000"
        )

    @pytest.fixture
    def agent_with_mocks(self, mock_litellm_info):
        """Create DocVerificationAgent with mocked dependencies.

        Patches remain active for the duration of the test.
        """
        with patch(f'{AGENT_MODULE}.LLMGatewayClient') as mock_gateway, \
             patch(f'{AGENT_MODULE}.OpenAIModel') as mock_model_class, \
             patch(f'{AGENT_MODULE}.Agent') as mock_agent_class:
            mock_gateway.get_client_info.return_value = mock_litellm_info
            mock_model_class.return_value = MagicMock()
            mock_agent_instance = MagicMock()
            mock_agent_class.return_value = mock_agent_instance

            from agentic_platform.agent.doc_verification_agent.doc_verification_agent import DocVerificationAgent
            instance = DocVerificationAgent()

            yield {
                "agent": instance,
                "mock_agent_class": mock_agent_class,
                "mock_agent_instance": mock_agent_instance,
            }

    def test_agent_initialization_does_not_create_strands_agent(self, mock_litellm_info):
        """Test that agent initialization does not create a Strands Agent (deferred to invoke)."""
        with patch(f'{AGENT_MODULE}.LLMGatewayClient') as mock_gateway, \
             patch(f'{AGENT_MODULE}.OpenAIModel') as mock_model_class, \
             patch(f'{AGENT_MODULE}.Agent') as mock_agent_class:
            mock_gateway.get_client_info.return_value = mock_litellm_info
            mock_model_class.return_value = MagicMock()

            from agentic_platform.agent.doc_verification_agent.doc_verification_agent import DocVerificationAgent
            DocVerificationAgent()

            # Agent is NOT created during __init__; it is deferred to _create_agent()
            mock_agent_class.assert_not_called()

    def test_create_agent_creates_fresh_strands_agent_with_tools(self, mock_litellm_info):
        """Test that _create_agent() creates a Strands Agent with verification tools."""
        with patch(f'{AGENT_MODULE}.LLMGatewayClient') as mock_gateway, \
             patch(f'{AGENT_MODULE}.OpenAIModel') as mock_model_class, \
             patch(f'{AGENT_MODULE}.Agent') as mock_agent_class:
            mock_gateway.get_client_info.return_value = mock_litellm_info
            mock_model_class.return_value = MagicMock()
            mock_agent_class.return_value = MagicMock()

            from agentic_platform.agent.doc_verification_agent.doc_verification_agent import DocVerificationAgent
            agent = DocVerificationAgent()
            agent._create_agent()

            mock_agent_class.assert_called_once()
            call_kwargs = mock_agent_class.call_args[1]
            assert 'tools' in call_kwargs
            assert len(call_kwargs['tools']) == 4
            assert 'system_prompt' in call_kwargs
            assert 'model' in call_kwargs

    def test_invoke_creates_fresh_agent_per_call(self, agent_with_mocks):
        """Test that invoke() creates a fresh Agent for each request (no state leakage)."""
        mocks = agent_with_mocks
        agent = mocks["agent"]
        mock_agent_class = mocks["mock_agent_class"]
        mock_agent_instance = mocks["mock_agent_instance"]
        mock_agent_instance.return_value = "Result"

        request1 = AgenticRequest.from_text("Doc 1", session_id="s1")
        request2 = AgenticRequest.from_text("Doc 2", session_id="s2")

        agent.invoke(request1)
        agent.invoke(request2)

        # Agent class should have been called twice (once per invoke)
        assert mock_agent_class.call_count == 2

    def test_agent_initialization_configures_openai_model(self, mock_litellm_info):
        """Test that agent initializes OpenAIModel with LiteLLM proxy config."""
        with patch(f'{AGENT_MODULE}.LLMGatewayClient') as mock_gateway, \
             patch(f'{AGENT_MODULE}.OpenAIModel') as mock_model_class, \
             patch(f'{AGENT_MODULE}.Agent'):
            mock_gateway.get_client_info.return_value = mock_litellm_info
            mock_model_class.return_value = MagicMock()

            from agentic_platform.agent.doc_verification_agent.doc_verification_agent import DocVerificationAgent
            DocVerificationAgent()

            mock_model_class.assert_called_once()
            call_kwargs = mock_model_class.call_args[1]
            assert call_kwargs['client_args']['api_key'] == "test-api-key"
            assert call_kwargs['client_args']['base_url'] == "http://localhost:4000"

    def test_invoke_returns_agentic_response(self, agent_with_mocks):
        """Test that invoke() returns AgenticResponse with correct structure."""
        mocks = agent_with_mocks
        agent = mocks["agent"]
        mocks["mock_agent_instance"].return_value = "Document verification complete. All checks passed."

        request = AgenticRequest.from_text(
            "Please verify this document", session_id="test-session-123"
        )
        response = agent.invoke(request)

        assert isinstance(response, AgenticResponse)
        assert response.message.role == "assistant"
        assert response.session_id == "test-session-123"
        assert response.metadata["agent_type"] == "doc_verification_agent"
        assert response.metadata["verification_performed"] is True

    def test_invoke_passes_text_to_strands_agent(self, agent_with_mocks):
        """Test that invoke() passes text content to the Strands agent."""
        mocks = agent_with_mocks
        agent = mocks["agent"]
        mock_agent_instance = mocks["mock_agent_instance"]
        mock_agent_instance.return_value = "Result"

        request = AgenticRequest.from_text(
            "Check this document for integrity issues", session_id="session-456"
        )
        agent.invoke(request)

        mock_agent_instance.assert_called_with("Check this document for integrity issues")

    def test_invoke_preserves_session_id(self, agent_with_mocks):
        """Test that invoke() preserves session_id from request."""
        mocks = agent_with_mocks
        agent = mocks["agent"]
        mocks["mock_agent_instance"].return_value = "Done"

        request = AgenticRequest.from_text(
            "Verify document", session_id="my-session-id"
        )
        response = agent.invoke(request)

        assert response.session_id == "my-session-id"

    def test_invoke_response_contains_agent_output_text(self, agent_with_mocks):
        """Test that response message contains the Strands agent output."""
        mocks = agent_with_mocks
        agent = mocks["agent"]
        mocks["mock_agent_instance"].return_value = "Verification complete: document is valid"

        request = AgenticRequest.from_text("Verify", session_id="s1")
        response = agent.invoke(request)

        assert response.text == "Verification complete: document is valid"

    def test_invoke_handles_agent_exception(self, agent_with_mocks):
        """Test error handling when the Strands agent raises an exception."""
        mocks = agent_with_mocks
        agent = mocks["agent"]
        mocks["mock_agent_instance"].side_effect = RuntimeError("LLM connection failed")

        request = AgenticRequest.from_text("Verify", session_id="err-session")

        with pytest.raises(RuntimeError, match="LLM connection failed"):
            agent.invoke(request)


class TestDocVerificationAgentStream:
    """Tests for DocVerificationAgent.invoke_stream."""

    @pytest.fixture
    def mock_litellm_info(self):
        """Create mock LiteLLMClientInfo."""
        return LiteLLMClientInfo(
            api_key="test-api-key",
            api_endpoint="http://localhost:4000"
        )

    @pytest.fixture
    def agent_with_mocks(self, mock_litellm_info):
        """Create DocVerificationAgent with mocked dependencies for streaming tests."""
        with patch(f'{AGENT_MODULE}.LLMGatewayClient') as mock_gateway, \
             patch(f'{AGENT_MODULE}.OpenAIModel') as mock_model_class, \
             patch(f'{AGENT_MODULE}.Agent') as mock_agent_class:
            mock_gateway.get_client_info.return_value = mock_litellm_info
            mock_model_class.return_value = MagicMock()
            mock_agent_instance = MagicMock()
            mock_agent_class.return_value = mock_agent_instance

            from agentic_platform.agent.doc_verification_agent.doc_verification_agent import DocVerificationAgent
            instance = DocVerificationAgent()

            yield {
                "agent": instance,
                "mock_agent_class": mock_agent_class,
                "mock_agent_instance": mock_agent_instance,
            }

    @pytest.mark.asyncio
    async def test_invoke_stream_yields_stream_events(self, agent_with_mocks):
        """Test that invoke_stream yields StreamEvent objects from the agent."""
        mocks = agent_with_mocks
        agent = mocks["agent"]
        mock_agent_instance = mocks["mock_agent_instance"]

        mock_text_event = TextDeltaEvent(
            session_id="stream-session",
            text="Hello"
        )

        async def mock_stream_async(text):
            yield {"chunk": "raw_event_1"}
            yield {"chunk": "raw_event_2"}

        mock_agent_instance.stream_async = mock_stream_async

        with patch(f'{AGENT_MODULE}.StrandsStreamingConverter') as mock_converter_class:
            mock_converter = MagicMock()
            mock_converter_class.return_value = mock_converter
            mock_converter.convert_chunks_to_events.return_value = [mock_text_event]

            request = AgenticRequest.from_text("Verify doc", session_id="stream-session")
            events = []
            async for event in agent.invoke_stream(request):
                events.append(event)

            assert len(events) == 2
            for event in events:
                assert event == mock_text_event

    @pytest.mark.asyncio
    async def test_invoke_stream_yields_error_event_on_exception(self, agent_with_mocks):
        """Test that invoke_stream yields an ErrorEvent when an exception occurs."""
        mocks = agent_with_mocks
        agent = mocks["agent"]
        mock_agent_instance = mocks["mock_agent_instance"]

        async def mock_stream_async(text):
            raise RuntimeError("Stream connection lost")
            yield  # noqa: F841

        mock_agent_instance.stream_async = mock_stream_async

        request = AgenticRequest.from_text("Verify doc", session_id="err-stream-session")
        events = []
        async for event in agent.invoke_stream(request):
            events.append(event)

        assert len(events) == 1
        error_event = events[0]
        assert isinstance(error_event, ErrorEvent)
        assert error_event.session_id == "err-stream-session"
        assert "Stream connection lost" in error_event.error

    @pytest.mark.asyncio
    async def test_invoke_stream_creates_fresh_agent(self, agent_with_mocks):
        """Test that invoke_stream creates a fresh Agent per call."""
        mocks = agent_with_mocks
        agent = mocks["agent"]
        mock_agent_class = mocks["mock_agent_class"]
        mock_agent_instance = mocks["mock_agent_instance"]

        async def mock_stream_async(text):
            return
            yield  # noqa: F841

        mock_agent_instance.stream_async = mock_stream_async

        request = AgenticRequest.from_text("Doc 1", session_id="s1")
        async for _ in agent.invoke_stream(request):
            pass

        # Agent class should have been called once for this invoke_stream call
        assert mock_agent_class.call_count == 1
