"""Imports between the files of a project (0.26.0).

`içe_aktar "lib.can"` (or `import "lib.can"`) brings in the function definitions of
another .can file. Rules:
- paths are relative to the project root and must stay inside it;
- an imported file may contain only function definitions and further imports;
  top-level code in an imported file is an error (importing never runs code);
- each file is imported once; cycles are an error;
- a function name may be defined only once across all the files.

Expansion happens before the program runs, so the interpreter and the lowering
see one ordinary program.
"""
from __future__ import annotations

from pathlib import Path

from .errors import CANError, located
from .compiler.ast import Stmt  # noqa: F401
from .compiler.lexer import lex
from .compiler.parser import Parser


def _inside(root: Path, relative: str, line: int) -> Path:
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


def expand_imports(program: list, root: Path) -> list:
    """Return the program with every import replaced by the imported function definitions.

    Imported definitions come first; the main file's statements keep their order."""
    root = Path(root)
    imported_fns: list = []
    done: set[Path] = set()
    defined: dict[str, str] = {}

    def claim(stmt, origin: str) -> None:
        if stmt.name in defined:
            raise CANError(located(f"{stmt.name}: fonksiyon {defined[stmt.name]} ve {origin} içinde iki kez tanımlı.",
                                   stmt.line, stmt.col))
        defined[stmt.name] = origin

    def load(statements, origin: str, chain: tuple) -> None:
        """Collect the definitions of an imported file (and of files it imports)."""
        for stmt in statements:
            if stmt.kind == "import":
                follow(stmt, chain)
            elif stmt.kind == "fn":
                claim(stmt, origin)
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
        load(Parser(tokens).parse(), stmt.name, chain + (target,))

    main_statements = []
    for stmt in program:
        if stmt.kind == "import":
            follow(stmt, ())
        else:
            if stmt.kind == "fn":
                claim(stmt, "ana dosya")
            main_statements.append(stmt)
    return imported_fns + main_statements
