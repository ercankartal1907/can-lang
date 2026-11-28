"""CAN IR data model (CAN_IR_VERSION 1).

Operands are typed. Plain strings are not operands, so the verifier can tell
a variable reference, a function reference, a block target and a literal
apart without guessing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, FrozenSet

from ..errors import CANError

CAN_VERSION = "0.74.0"
CAN_IR_VERSION = 1
CAN_IR_FORMAT = "can-ir"
MAX_INT_BITS = 4096


class IRValidationError(CANError):
    """Raised when a CAN IR module is malformed or unsafe."""


class IRRuntimeError(CANError):
    """Raised when an IR program traps: overflow, division by zero, budget, denied call."""


class TypeKind(str, Enum):
    VOID = "void"
    BOOL = "bool"
    INT = "int"
    FLOAT = "float"
    STRING = "string"
    BYTE = "byte"
    ARRAY = "array"
    STRUCT = "struct"
    POINTER = "pointer"
    FUNCTION = "function"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class CANType:
    kind: TypeKind
    name: str = ""
    bits: int = 0
    signed: bool = True
    element: "CANType | None" = None  # for ARRAY: the scalar element type
    signature: Any = None  # for FUNCTION: (tuple of parameter types, result type)


@dataclass(frozen=True)
class VarRef:
    """Reference to a parameter, an instruction result or a module constant."""
    name: str


@dataclass(frozen=True)
class FuncRef:
    """Callee name for a `call` instruction (first operand)."""
    name: str


@dataclass(frozen=True)
class SysRef:
    """Name of a system call (first operand of `syscall`)."""
    name: str


@dataclass(frozen=True)
class BlockRef:
    """Branch target. Must name a block in the same function."""
    name: str


@dataclass(frozen=True)
class Literal:
    type: CANType
    value: Any


@dataclass(frozen=True)
class TypeOperand:
    """Carries the result type of a `phi` (first operand). Never a value."""
    type: CANType


Operand = VarRef | FuncRef | SysRef | BlockRef | Literal | TypeOperand


@dataclass
class CANInstruction:
    opcode: str
    operands: list[Operand] = field(default_factory=list)
    result: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class CANBasicBlock:
    name: str
    instructions: list[CANInstruction] = field(default_factory=list)


@dataclass
class CANFunction:
    name: str
    parameters: list[tuple[str, CANType]] = field(default_factory=list)
    return_type: CANType = field(default_factory=lambda: CANType(TypeKind.VOID))
    blocks: list[CANBasicBlock] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class CANModule:
    name: str
    ir_version: int = CAN_IR_VERSION
    functions: list[CANFunction] = field(default_factory=list)
    constants: dict[str, Literal] = field(default_factory=dict)
    capabilities: FrozenSet[str] = field(default_factory=frozenset)
    metadata: dict[str, Any] = field(default_factory=dict)


# `phi` picks a value by the predecessor block it came from. Operands:
#   [TypeOperand(T), VarRef(v1), BlockRef(p1), VarRef(v2), BlockRef(p2), ...]
# `load`/`store` are intentionally absent: memory operations are not part of
# IR version 1 yet. Adding them requires a pointer-typed model first.
ALLOWED_OPCODES = frozenset({
    "const", "phi", "list_make", "list_get", "list_set", "len", "to_text", "to_int", "to_float", "text_upper", "text_lower", "text_contains", "text_trim", "text_starts", "text_ends", "make_closure",
    "add", "sub", "mul", "div", "mod",
    "eq", "ne", "lt", "le", "gt", "ge",
    "and", "or", "not",
    "call", "call_value", "syscall",
    "branch", "conditional_branch", "return",
})

TERMINATORS = frozenset({"branch", "conditional_branch", "return"})
