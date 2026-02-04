from dataclasses import dataclass, field
from typing import Any
from uuid import UUID


@dataclass(slots=True)
class RPCRequest:
    """RPC request message structure."""

    action: str
    user_id: UUID
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "action": self.action,
            "user_id": str(self.user_id),
            "payload": self.payload,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RPCRequest":
        """Create from dictionary."""
        return cls(
            action=data["action"],
            user_id=UUID(data["user_id"]),
            payload=data.get("payload", {}),
        )


@dataclass(slots=True)
class RPCResponse:
    """RPC response message structure."""

    success: bool
    data: Any = None
    error: str | None = None
    error_code: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "success": self.success,
            "data": self.data,
            "error": self.error,
            "error_code": self.error_code,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RPCResponse":
        """Create from dictionary."""
        return cls(
            success=data["success"],
            data=data.get("data"),
            error=data.get("error"),
            error_code=data.get("error_code"),
        )

    @classmethod
    def ok(cls, data: Any = None) -> "RPCResponse":
        """Create successful response."""
        return cls(success=True, data=data)

    @classmethod
    def fail(cls, error: str, error_code: str = "ERROR") -> "RPCResponse":
        """Create error response."""
        return cls(success=False, error=error, error_code=error_code)
