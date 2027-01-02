"""Imports between the files of a project (0.26.0).

`içe_aktar "lib.can"` (or `import "lib.can"`) brings in the definitions of
another .can file. Rules:
- paths are relative to the project root and must stay inside it;
- an imported file may contain only function definitions, record definitions (0.82.0),
  constants and further imports; a constant is a top-level `let` whose value is a
  literal (a number, text, bool, or a list or map of those). Any other top-level code
  in an imported file is an error (importing never runs code);
- each file is imported once; cycles are an error;
- a function, record or constant name may be defined only once across all the files;
- a name that starts with `_` is private (0.82.0, decision 0024): no other file may use it.

Expansion happens before the program runs, so the interpreter and the lowering
see one ordinary program.
"""
from __future__ import annotations

import re
from pathlib import Path

from .errors import CANError, located
from .compiler.ast import Stmt  # noqa: F401
from .compiler.lexer import lex
from .compiler.parser import Parser


STDLIB_DIR = Path(__file__).resolve().parent / "stdlib"


def _inside(root: Path, relative: str, line: int) -> Path:
    if relative.startswith("std/") and ".." not in relative and "\\" not in relative:
        # 2.7.0: the standard library ships inside the can package: içe_aktar "std/matematik.can"
        library = STDLIB_DIR / relative[4:]
        if library.suffix == ".can" and library.parent == STDLIB_DIR and library.is_file():
            return library
        raise CANError(located(f"standart kütüphane dosyası yok: {relative} (kullanılabilir: {', '.join(sorted(p.name for p in STDLIB_DIR.glob('*.can')))})", line))
    if "\x00" in relative:
        raise CANError(located("içe aktarma yolu NUL karakteri içeremez.", line))
    path = Path(relative)
    if path.is_absolute() or path.drive or ".." in path.parts or not relative or path.suffix != ".can":
        raise CANError(located(f"içe aktarma yolu proje içinde bir .can dosyası olmalı: {relative!r}", line))
    resolved = (root / path).resolve()
    if root.resolve() not in resolved.parents:
        raise CANError(located(f"içe aktarma yolu proje klasörünün dışına çıkıyor: {relative!r}", line))
    if not resolved.is_file():
        raise CANError(located(f"içe aktarılan dosya bulunamadı: {relative}", line))
    return resolved


def _is_constant(expr) -> bool:
    if expr is None:
        return False
    if expr.kind == "literal":
        return True
    if expr.kind == "unary" and expr.value == "-":
        return expr.left is not None and expr.left.kind == "literal"
    if expr.kind in ("list", "map"):
        return all(_is_constant(x) for x in (expr.args or []))
    return False


_POSITION = re.compile(r"\b(?:line|col)=\d+")
_KIND_WORD = {"fn": "fonksiyon", "record": "kayıt", "let": "sabit"}


def expand_imports(program: list, root: Path, tokens=None) -> list:
    """Return the program with every import replaced by the imported function definitions.

    Imported definitions come first; the main file's statements keep their order."""
    root = Path(root)
    imported_fns: list = []
    done: set[Path] = set()
    defined: dict[str, str] = {}
    kinds: dict[str, str] = {}
    bodies: dict[str, str] = {}
    scanned: list = []  # (origin, tokens) of every file, for the private-name check

    def claim(stmt, origin: str) -> bool:
        """False: the same definition, word for word, came in from another file already (2.18.18): one copy is enough."""
        body = _POSITION.sub("", repr(stmt))
        if stmt.name in defined and stmt.kind == "fn" and bodies.get(stmt.name) == body and "ana dosya" not in (origin, defined[stmt.name]):
            return False
        bodies[stmt.name] = body
        if stmt.name in defined:
            raise CANError(located(f"{stmt.name}: {_KIND_WORD[stmt.kind]} {defined[stmt.name]} ve {origin} içinde iki kez tanımlı.",
                                   stmt.line, stmt.col))
        defined[stmt.name] = origin
        kinds[stmt.name] = stmt.kind
        return True

    def load(statements, origin: str, chain: tuple) -> None:
        """Collect the definitions of an imported file (and of files it imports)."""
        for stmt in statements:
            if stmt.kind == "import":
                follow(stmt, chain)
            elif stmt.kind in ("fn", "record"):
                if claim(stmt, origin): imported_fns.append(stmt)
                stmt.origin = origin
            elif stmt.kind == "let" and _is_constant(stmt.expr):
                claim(stmt, origin)
                stmt.origin = origin
                imported_fns.append(stmt)
            else:
                raise CANError(located(f"{origin}: içe aktarılan dosyada üst düzey kod olamaz.", stmt.line, stmt.col))

    def follow(stmt, chain: tuple) -> None:
        target = _inside(root, stmt.name, stmt.line)
        if target in chain:
            raise CANError(located(f"döngüsel içe aktarma: {stmt.name}", stmt.line, stmt.col))
        if target in done:
            return
        done.add(target)
        try:
            tokens = lex(target.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as exc:
            raise CANError(f"{stmt.name} okunamadı: {exc}") from exc
        scanned.append((stmt.name, tokens))
        load(Parser(tokens).parse(), stmt.name, chain + (target,))

    main_statements = []
    for stmt in program:
        if stmt.kind == "import":
            follow(stmt, ())
        else:
            if stmt.kind in ("fn", "record"):
                claim(stmt, "ana dosya")
            elif stmt.kind == "let" and kinds.get(stmt.name) == "let":
                claim(stmt, "ana dosya")
            elif stmt.kind == "let" and stmt.name.startswith("_") and stmt.name not in defined:
                defined[stmt.name] = "ana dosya"
            main_statements.append(stmt)
    if tokens is not None:
        scanned.append(("ana dosya", tokens))
    private = {name: origin for name, origin in defined.items() if name.startswith("_")}
    for origin, toks in scanned:
        for tok in toks:
            owner = private.get(tok.value) if tok.kind == "IDENT" else None
            if owner is not None and owner != origin:
                raise CANError(located(f"{tok.value}: özel ad (_ ile başlar), yalnızca {owner} içinde kullanılabilir.",
                                       tok.line, tok.col))
    return imported_fns + main_statements
