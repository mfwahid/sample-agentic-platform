"""Tests for doc_verification_agent.py

Tests the DocVerificationAgent class with mocked external dependencies.
"""
import pytest
from unittest.mock import patch, MagicMock

from agentic_platform.core.models.api_models import AgenticRequest, AgenticResponse
from agentic_platform.core.models.memory_models import Message, TextContent
from agentic_platform.core.models.llm_models import LiteLLMClientInfo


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
    def agent(self, mock_litellm_info):
        """Create DocVerificationAgent with mocked dependencies."""
        with patch(
            'agentic_platform.agent.doc_verification_agent.doc_verification_agent.LLMGatewayClient'
        ) as mock_gateway, patch(
            'agentic_platform.agent.doc_verification_agent.doc_verification_agent.OpenAIModel'
        ) as mock_model_class, patch(
            'agentic_platform.agent.doc_verification_agent.doc_verification_agent.Agent'
        ) as mock_agent_class:
            mock_gateway.get_client_info.return_value = mock_litellm_info
            mock_model_class.return_value = MagicMock()
            mock_agent_class.return_value = MagicMock()

            from agentic_platform.agent.doc_verification_agent.doc_verification_agent import DocVerificationAgent
            instance = DocVerificationAgent()
            instance._mock_agent_class = mock_agent_class
            return instance

    def test_agent_initialization_creates_strands_agent_with_tools(self, mock_litellm_info):
        """Test that agent initialization creates Strands agent with verification tools."""
        with patch(
            'agentic_platform.agent.doc_verification_agent.doc_verification_agent.LLMGatewayClient'
        ) as mock_gateway, patch(
            'agentic_platform.agent.doc_verification_agent.doc_verification_agent.OpenAIModel'
        ) as mock_model_class, patch(
            'agentic_platform.agent.doc_verification_agent.doc_verification_agent.Agent'
        ) as mock_agent_class:
            mock_gateway.get_client_info.return_value = mock_litellm_info
            mock_model_class.return_value = MagicMock()
            mock_agent_class.return_value = MagicMock()

            from agentic_platform.agent.doc_verification_agent.doc_verification_agent import DocVerificationAgent
            agent = DocVerificationAgent()

            # Verify Agent was called with tools
            mock_agent_class.assert_called_once()
            call_kwargs = mock_agent_class.call_args[1]
            assert 'tools' in call_kwargs
            assert len(call_kwargs['tools']) == 4
            assert 'system_prompt' in call_kwargs
            assert 'model' in call_kwargs

    def test_agent_initialization_configures_openai_model(self, mock_litellm_info):
        """Test that agent initializes OpenAIModel with LiteLLM proxy config."""
        with patch(
            'agentic_platform.agent.doc_verification_agent.doc_verification_agent.LLMGatewayClient'
        ) as mock_gateway, patch(
            'agentic_platform.agent.doc_verification_agent.doc_verification_agent.OpenAIModel'
        ) as mock_model_class, patch(
            'agentic_platform.agent.doc_verification_agent.doc_verification_agent.Agent'
        ):
            mock_gateway.get_client_info.return_value = mock_litellm_info
            mock_model_class.return_value = MagicMock()

            from agentic_platform.agent.doc_verification_agent.doc_verification_agent import DocVerificationAgent
            DocVerificationAgent()

            mock_model_class.assert_called_once()
            call_kwargs = mock_model_class.call_args[1]
            assert call_kwargs['client_args']['api_key'] == "test-api-key"
            assert call_kwargs['client_args']['base_url'] == "http://localhost:4000"

    def test_invoke_returns_agentic_response(self, agent):
        """Test that invoke() returns AgenticResponse with correct structure."""
        # Setup mock Strands agent response
        agent.agent.return_value = "Document verification complete. All checks passed."

        request = AgenticRequest.from_text(
            "Please verify this document", session_id="test-session-123"
        )
        response = agent.invoke(request)

        assert isinstance(response, AgenticResponse)
        assert response.message.role == "assistant"
        assert response.session_id == "test-session-123"
        assert response.metadata["agent_type"] == "doc_verification_agent"
        assert response.metadata["verification_performed"] is True

    def test_invoke_passes_text_to_strands_agent(self, agent):
        """Test that invoke() passes text content to the Strands agent."""
        agent.agent.return_value = "Result"

        request = AgenticRequest.from_text(
            "Check this document for integrity issues", session_id="session-456"
        )
        agent.invoke(request)

        agent.agent.assert_called_once_with("Check this document for integrity issues")

    def test_invoke_preserves_session_id(self, agent):
        """Test that invoke() preserves session_id from request."""
        agent.agent.return_value = "Done"

        request = AgenticRequest.from_text(
            "Verify document", session_id="my-session-id"
        )
        response = agent.invoke(request)

        assert response.session_id == "my-session-id"

    def test_invoke_response_contains_agent_output_text(self, agent):
        """Test that response message contains the Strands agent output."""
        agent.agent.return_value = "Verification complete: document is valid"

        request = AgenticRequest.from_text("Verify", session_id="s1")
        response = agent.invoke(request)

        assert response.text == "Verification complete: document is valid"

    def test_invoke_handles_agent_exception(self, agent):
        """Test error handling when the Strands agent raises an exception."""
        agent.agent.side_effect = RuntimeError("LLM connection failed")

        request = AgenticRequest.from_text("Verify", session_id="err-session")

        with pytest.raises(RuntimeError, match="LLM connection failed"):
            agent.invoke(request)
