from typing import Any, Generic, TypeVar, Optional
from pydantic import BaseModel

T = TypeVar("T")

class ApiResponse(BaseModel, Generic[T]):
    """Standardized API Response wrapper."""
    success: bool
    message: str
    data: Optional[T] = None

def success_response(data: Any = None, message: str = "Operation successful") -> dict:
    """Return a successful API response dictionary."""
    return {"success": True, "message": message, "data": data}

def error_response(message: str = "Operation failed", success: bool = False) -> dict:
    """Return an error API response dictionary."""
    return {"success": False, "message": message, "data": None}
