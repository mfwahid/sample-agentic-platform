"""Tests for doc_verification_agent server.py

Tests the FastAPI server endpoints with mocked controller.
"""
import os
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from agentic_platform.core.models.api_models import AgenticResponse
from agentic_platform.core.models.memory_models import Message

# Set env var before importing server (DocVerificationAgent init needs it)
os.environ.setdefault('LITELLM_KEY', 'test-key')


@pytest.fixture
def client():
    """Create test client with mocked agent to avoid real LLM connections."""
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
        import agentic_platform.agent.doc_verification_agent.server as srv
        importlib.reload(srv)
        yield TestClient(srv.app)


class TestHealthEndpoints:
    """Tests for health check endpoints."""

    def test_health_returns_200_with_status_healthy(self, client):
        """Test GET /health returns 200 with status healthy."""
        response = client.get("/health")

        assert response.status_code == 200
        assert response.json() == {"status": "healthy"}

    def test_ping_returns_200(self, client):
        """Test GET /ping returns 200."""
        response = client.get("/ping")

        assert response.status_code == 200
        assert response.json() == {"status": "healthy"}


class TestInvocationEndpoints:
    """Tests for invocation endpoints."""

    def test_invocations_returns_200_with_correct_response(self, client):
        """Test POST /invocations with valid request body returns 200."""
        mock_response = AgenticResponse(
            session_id="test-session-123",
            message=Message.from_text("assistant", "Document verification complete"),
            metadata={"agent_type": "doc_verification_agent", "verification_performed": True}
        )

        with patch(
            'agentic_platform.agent.doc_verification_agent.doc_verification_controller.agent'
        ) as mock_agent:
            mock_agent.invoke.return_value = mock_response

            request_body = {
                "message": {
                    "role": "user",
                    "content": [{"type": "text", "text": "Please verify this document"}]
                },
                "session_id": "test-session-123"
            }

            response = client.post("/invocations", json=request_body)

        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == "test-session-123"
        assert data["message"]["role"] == "assistant"
        assert data["metadata"]["agent_type"] == "doc_verification_agent"

    def test_invoke_endpoint_works_same_as_invocations(self, client):
        """Test POST /invoke works same as /invocations."""
        mock_response = AgenticResponse(
            session_id="invoke-session",
            message=Message.from_text("assistant", "Verification result"),
            metadata={"agent_type": "doc_verification_agent"}
        )

        with patch(
            'agentic_platform.agent.doc_verification_agent.doc_verification_controller.agent'
        ) as mock_agent:
            mock_agent.invoke.return_value = mock_response

            request_body = {
                "message": {
                    "role": "user",
                    "content": [{"type": "text", "text": "Verify my document"}]
                },
                "session_id": "invoke-session"
            }

            response = client.post("/invoke", json=request_body)

        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == "invoke-session"
        assert data["message"]["role"] == "assistant"

    def test_invocations_with_invalid_body_returns_422(self, client):
        """Test POST /invocations with invalid body returns validation error."""
        response = client.post("/invocations", json={"invalid": "body"})

        assert response.status_code == 422
