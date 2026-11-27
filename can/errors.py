"""Shared error types for every CAN layer (runtime, IR, migration)."""


class CANError(Exception):
    """Base error for CAN. Runtime and IR errors derive from this."""


import re as _re

_LOCATED = _re.compile(r"^\d+\. satır(, \d+\. sütun)?:")


def located(message: str, line: int, col: int = 0) -> str:
    """Prefix an error with its position, once. The innermost node wins."""
    if not line or _LOCATED.match(message):
        return message
    if col:
        return f"{line}. satır, {col}. sütun: {message}"
    return f"{line}. satır: {message}"
