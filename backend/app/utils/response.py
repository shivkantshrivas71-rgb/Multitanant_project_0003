from typing import Any


def success_response(message: str, data: Any = None) -> dict:
    """Return a standardized API success envelope."""
    return {
        "success": True,
        "message": message,
        "data": data if data is not None else {},
    }


def error_response(message: str, detail: Any = None) -> dict:
    """Return a standardized API error envelope."""
    return {
        "success": False,
        "message": message,
        "detail": detail if detail is not None else message,
    }
