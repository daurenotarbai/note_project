"""Tests for messaging/RPC functionality."""

import pytest

from src.infrastructure.messaging.schemas import RPCRequest, RPCResponse


# ============================================================================
# RPC Schema Tests
# ============================================================================


class TestRPCRequest:
    """Tests for RPCRequest schema."""

    def test_to_dict(self):
        """Test serialization to dict."""
        from uuid import uuid4

        user_id = uuid4()
        request = RPCRequest(
            action="note.create",
            user_id=user_id,
            payload={"title": "Test", "content": "Content"},
        )

        data = request.to_dict()

        assert data["action"] == "note.create"
        assert data["user_id"] == str(user_id)
        assert data["payload"]["title"] == "Test"

    def test_from_dict(self):
        """Test deserialization from dict."""
        from uuid import uuid4

        user_id = uuid4()
        data = {
            "action": "note.get",
            "user_id": str(user_id),
            "payload": {"note_id": "123"},
        }

        request = RPCRequest.from_dict(data)

        assert request.action == "note.get"
        assert request.user_id == user_id
        assert request.payload["note_id"] == "123"

    def test_from_dict_empty_payload(self):
        """Test deserialization with missing payload."""
        from uuid import uuid4

        user_id = uuid4()
        data = {
            "action": "note.list",
            "user_id": str(user_id),
        }

        request = RPCRequest.from_dict(data)

        assert request.payload == {}


class TestRPCResponse:
    """Tests for RPCResponse schema."""

    def test_ok_response(self):
        """Test creating success response."""
        response = RPCResponse.ok({"id": "123", "title": "Test"})

        assert response.success is True
        assert response.data["id"] == "123"
        assert response.error is None

    def test_fail_response(self):
        """Test creating error response."""
        response = RPCResponse.fail("Note not found", "NOT_FOUND")

        assert response.success is False
        assert response.error == "Note not found"
        assert response.error_code == "NOT_FOUND"
        assert response.data is None

    def test_to_dict(self):
        """Test serialization to dict."""
        response = RPCResponse.ok({"result": "success"})
        data = response.to_dict()

        assert data["success"] is True
        assert data["data"]["result"] == "success"

    def test_from_dict_success(self):
        """Test deserialization of success response."""
        data = {
            "success": True,
            "data": {"id": "123"},
            "error": None,
            "error_code": None,
        }

        response = RPCResponse.from_dict(data)

        assert response.success is True
        assert response.data["id"] == "123"

    def test_from_dict_error(self):
        """Test deserialization of error response."""
        data = {
            "success": False,
            "data": None,
            "error": "Something went wrong",
            "error_code": "INTERNAL_ERROR",
        }

        response = RPCResponse.from_dict(data)

        assert response.success is False
        assert response.error == "Something went wrong"
        assert response.error_code == "INTERNAL_ERROR"
