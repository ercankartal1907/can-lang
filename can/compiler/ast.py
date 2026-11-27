"""AST nodes: expressions and statements. Both carry a line and column."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any

@dataclass
class Expr:
    kind: str
    value: Any = None
    left: Any = None
    right: Any = None
    args: Any = None
    line: int = 0
    col: int = 0

@dataclass
class Stmt:
    kind: str
    name: Any = None
    expr: Any = None
    body: Any = None
    otherwise: Any = None
    params: Any = None
    declared_type: Any = None
    param_types: Any = None
    return_type: Any = None
    index: Any = None
    line: int = 0
    col: int = 0

