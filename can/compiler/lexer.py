"""Lexer: source text to tokens. Keywords are bilingual (Turkish and English)."""
from __future__ import annotations
import re
from dataclasses import dataclass
from typing import Any, List
from ..errors import CANError
from ..security import SecurityPolicy

KEYWORDS = {
    "break": "BREAK", "kır": "BREAK", "continue": "CONTINUE", "devam": "CONTINUE",
    "for": "FOR", "her": "FOR", "in": "IN", "içinde": "IN",
    "import": "IMPORT", "içe_aktar": "IMPORT",
    "let": "LET", "değişken": "LET",
    "print": "PRINT", "yazdır": "PRINT", "yaz": "PRINT",
    "if": "IF", "eğer": "IF",
    "else": "ELSE", "değilse": "ELSE",
    "while": "WHILE", "iken": "WHILE",
    "true": "TRUE", "doğru": "TRUE",
    "false": "FALSE", "yanlış": "FALSE",
    "and": "AND", "ve": "AND",
    "or": "OR", "veya": "OR",
    "not": "NOT", "değil": "NOT",
    "fn": "FN", "fonksiyon": "FN",
    "return": "RETURN", "döndür": "RETURN",
    "end": "END", "son": "END",
    "null": "NULL", "boş": "NULL",
    "record": "RECORD", "kayıt": "RECORD",
}

TOKEN_RE = re.compile(
    r'(?P<SPACE>\s+)|(?P<COMMENT>\#.*)|'
    r'(?P<STRING>"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')|'
    r'(?P<NUMBER>0[xX][0-9a-fA-F]+|0[bB][01]+|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|'
    r'(?P<OP>==|!=|<=|>=|//|[+\-*/%<>=(),:.\[\]{}])|'
    r'(?P<IDENT>[^\W\d]\w*)|(?P<BAD>.)',
    re.UNICODE
)

@dataclass
class Token:
    kind: str
    value: Any
    line: int
    col: int = 0


def lex(source: str, policy=None) -> List[Token]:
    policy = policy or SecurityPolicy()
    if len(source) > policy.max_source_chars:
        raise CANError("Kaynak kod boyutu güvenlik sınırını aştı.")
    tokens = []
    line = 1
    for match in TOKEN_RE.finditer(source):
        kind, value = match.lastgroup, match.group()
        col = match.start() - source.rfind("\n", 0, match.start())
        n_before = len(tokens)
        if kind == "SPACE":
            line += value.count("\n")
            continue
        if kind == "COMMENT":
            continue
        if kind == "BAD":
            raise CANError(f"{line}. satır: Tanınmayan karakter: {value!r}")
        if kind == "STRING":
            import ast
            try:
                value = ast.literal_eval(value)
            except Exception:
                raise CANError(f"{line}. satır: Metin ifadesi hatalı.")
            tokens.append(Token("STRING", value, line))
        elif kind == "NUMBER":
            if len(value) > 1300:
                raise CANError(f"{line}. satır: Sayısal sabit güvenlik sınırını aştı.")
            try:
                if value[:2] in ("0x", "0X", "0b", "0B"):          # 0.92.0: hexadecimal and binary integers
                    tokens.append(Token("NUMBER", int(value, 0), line))
                else:
                    tokens.append(Token("NUMBER", float(value) if ("." in value or "e" in value.lower()) else int(value), line))
            except ValueError as ex:
                raise CANError(f"{line}. satır: Geçersiz sayısal sabit.") from ex
        elif kind == "IDENT":
            tokens.append(Token(KEYWORDS.get(value.lower(), "IDENT"), value, line))
        else:
            tokens.append(Token(value, value, line))
        for tok in tokens[n_before:]:
            tok.col = col
        if len(tokens) > policy.max_tokens:
            raise CANError("Token sayısı güvenlik sınırını aştı.")
        line += value.count("\n") if isinstance(value, str) and kind != "STRING" else 0
    tokens.append(Token("EOF", None, line, 1))
    return tokens

