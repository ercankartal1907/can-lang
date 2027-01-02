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

CAN_VERSION = "2.18.21"
CAN_IR_VERSION = 1
CAN_IR_FORMAT = "can-ir"
MAX_INT_BITS = 4096

# Fixed-width integers (0.86.0, decision 0021): name -> (bits, signed). `tam` is the 64-bit signed one.
FIXED_INTS = {"u8": (8, False), "u16": (16, False), "u32": (32, False),
              "i8": (8, True), "i16": (16, True), "i32": (32, True)}
BIT_OPS = {"bit_and": 2, "bit_or": 2, "bit_xor": 2, "bit_not": 1, "bit_shl": 2, "bit_shr": 2}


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
    RESULT = "result"
    MAP = "map"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class CANType:
    kind: TypeKind
    name: str = ""
    bits: int = 0
    signed: bool = True
    element: "CANType | None" = None  # for ARRAY: the scalar element type
    signature: Any = None  # for FUNCTION: (tuple of parameter types, result type)
    key: "CANType | None" = None  # for MAP: the key type (`element` is the value type)
    fields: tuple = ()  # for STRUCT: ((field name, field type), ...) in declaration order; `name` is the record's name


def is_fixed(ctype) -> bool:
    """True for an integer type that is not the plain 64-bit signed `tam`."""
    return ctype is not None and ctype.kind is TypeKind.INT and not (ctype.bits == 64 and ctype.signed)


def int_type_name(ctype) -> str:
    return ("i" if ctype.signed else "u") + str(ctype.bits)


def int_range(ctype) -> tuple:
    bits = ctype.bits
    return (-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if ctype.signed else (0, (1 << bits) - 1)


@dataclass(frozen=True)
class Record:
    """A record value (0.86.0, decision 0019): immutable, so a change makes a new one.
    Shared by the interpreter, the IR evaluator and the VM, so all three print it the same way."""
    name: str
    fields: tuple   # field names, in declaration order
    values: tuple

    def __repr__(self):  # so a record inside a list prints the same way as a record on its own
        return str(self)

    def __str__(self):
        shown = ", ".join(f"{n}: {v!r}" if isinstance(v, str) else f"{n}: {v}"
                          for n, v in zip(self.fields, self.values))
        return f"{self.name}({shown})"


@dataclass(frozen=True)
class Result:
    """A result value (0.86.0, decision 0020): a value (ok) or an error text. Shared by all engines."""
    ok: bool
    value: Any   # the value when ok, the error text otherwise

    def __str__(self):
        return f"tamam({self.value!r})" if self.ok and isinstance(self.value, str) else (
            f"tamam({self.value})" if self.ok else f"hata({self.value!r})")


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
    "const", "phi", "result_ok", "result_err", "result_is_ok", "result_value", "result_error", "try_int", "try_float", "map_make", "map_get", "map_set", "map_has", "map_keys", "map_values", "map_remove", "int_cast", "bit_and", "bit_or", "bit_xor", "bit_not", "bit_shl", "bit_shr", "record_make", "record_get", "record_set", "list_make", "list_fill", "list_append", "list_get", "list_set", "slice", "len", "to_text", "to_int", "to_float", "text_upper", "text_lower", "text_contains", "text_trim", "text_starts", "text_ends", "make_closure",
    "add", "sub", "mul", "div", "mod", "floordiv",   # `div` truncates (floats, internal); `floordiv` is the language's `//`
    "eq", "ne", "lt", "le", "gt", "ge",
    "and", "or", "not",
    "call", "call_value", "syscall",
    "branch", "conditional_branch", "return",
})

TERMINATORS = frozenset({"branch", "conditional_branch", "return"})
