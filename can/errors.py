"""Shared error types for every CAN layer (runtime, IR, migration)."""


class CANError(Exception):
    """Base error for CAN. Runtime and IR errors derive from this."""


import re as _re

_LOCATED = _re.compile(r"^\d+\. satır(, \d+\. sütun)?:")


def shown(exc) -> str:
    """An error as the command line and the Studio write it: a run-time stop gets the line where it happened (2.18.18)."""
    where = getattr(exc, "where", None)
    if where is None: return str(exc)
    return located((f"{where[1]} içinde: " if where[1] else "") + str(exc), where[0])


def located(message: str, line: int, col: int = 0) -> str:
    """Prefix an error with its position, once. The innermost node wins."""
    if not line or _LOCATED.match(message):
        return message
    if col:
        return f"{line}. satır, {col}. sütun: {message}"
    return f"{line}. satır: {message}"
