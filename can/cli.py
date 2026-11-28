"""Command-line runner for CAN 0.73.0. Subcommand: `can migrate <old> <new>`."""
import argparse
import sys
from pathlib import Path

from .engine import ENGINES, run_program
from .runtime import Interpreter, CANError
from .security import SecurityPolicy


CLI_DEFAULT_GRANTS = frozenset({"console.write"})


def _compile_main(argv):
    """can compile <dosya.can> -o <dosya.canbc>: lower, compile and write the binary bytecode."""
    from .bytecode import compile_module
    from .bytecode_format import encode
    parser = argparse.ArgumentParser(prog="can compile")
    parser.add_argument("source")
    parser.add_argument("-o", "--output", required=True)
    args = parser.parse_args(argv)
    try:
        source_path = Path(args.source)
        project_root = None
        if source_path.suffix == ".canproj":
            from .project import load_project
            project = load_project(source_path)
            source_path, project_root = project.entry, project.root
        source = source_path.read_text(encoding="utf-8")
        from .engine import load_program
        from .lower import lower_statements
        root = project_root if project_root is not None else source_path.parent
        data = encode(compile_module(lower_statements(load_program(source, root))))
        Path(args.output).write_bytes(data)
    except (OSError, CANError) as exc:
        print("CAN Hatası:", exc)
        return 1
    print(f"{len(data)} bayt -> {args.output}")
    return 0


def _run_project_main(argv):
    """can <proje.canproj> [--allow ...]: run the entry file in the project's sandbox."""
    from .engine import run_program
    from .project import load_project
    parser = argparse.ArgumentParser(prog="can <proje.canproj>")
    parser.add_argument("file")
    parser.add_argument("--allow", default="")
    parser.add_argument("--engine", default="auto", choices=ENGINES)
    args = parser.parse_args(argv)
    grants = CLI_DEFAULT_GRANTS | frozenset(x.strip() for x in args.allow.split(",") if x.strip())
    try:
        project = load_project(args.file)
        for cap in sorted(project.permissions - grants):
            print(f"uyarı: proje '{cap}' istiyor ama verilmedi; --allow {cap} ile verebilirsin.", file=sys.stderr)
        source = project.entry.read_text(encoding="utf-8")
        run_program(source, grants, str(project.sandbox), print, engine=args.engine, root=project.root)
    except (OSError, CANError) as exc:
        print("CAN Hatası:", exc)
        return 1
    return 0


def _run_bytecode_main(argv):
    """can <dosya.canbc>: decode (verified) and run on the VM."""
    from .bytecode import VM
    from .bytecode_format import decode
    from .lower import TOPLEVEL
    parser = argparse.ArgumentParser(prog="can <dosya.canbc>")
    parser.add_argument("file")
    parser.add_argument("--allow", default="")
    parser.add_argument("--sandbox", default=".can_sandbox")
    args = parser.parse_args(argv)
    grants = CLI_DEFAULT_GRANTS | frozenset(x.strip() for x in args.allow.split(",") if x.strip())
    try:
        compiled = decode(Path(args.file).read_bytes())
        VM(compiled, granted=grants, output=print, sandbox=args.sandbox).call(TOPLEVEL, [])
    except (OSError, CANError) as exc:
        print("CAN Hatası:", exc)
        return 1
    return 0


def _safe_console() -> None:
    """Pipes on Windows use the locale code page; never crash on a character it cannot show."""
    import sys
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def main():
    import sys
    _safe_console()
    if len(sys.argv) > 1 and sys.argv[1] == "migrate":
        from .migrate import main as migrate_main
        raise SystemExit(migrate_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "compile":
        raise SystemExit(_compile_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1].endswith(".canbc"):
        raise SystemExit(_run_bytecode_main(sys.argv[1:]))
    if len(sys.argv) > 1 and sys.argv[1].endswith(".canproj"):
        raise SystemExit(_run_project_main(sys.argv[1:]))
    parser = argparse.ArgumentParser(
        prog="can",
        description="CAN 0.73.0 bilingual capability-secured language runner",
    )
    parser.add_argument("file", nargs="?", help=".can dosyası")
    parser.add_argument("--version", action="version", version="CAN 0.73.0")
    parser.add_argument("--sandbox", default=".can_sandbox", help="CAN dosya erişim kökü")
    parser.add_argument(
        "--allow", default="",
        help="Ek izinler (console.write varsayılan); ör. filesystem.read,filesystem.write",
    )
    parser.add_argument(
        "--engine", default="auto", choices=ENGINES,
        help="auto: VM when the program lowers, else interpreter; interp; vm",
    )
    args = parser.parse_args()
    # Printing to the user's own terminal is granted by default in the CLI.
    # The library default stays strict (no grants) so embedders must opt in.
    grants = CLI_DEFAULT_GRANTS | frozenset(x.strip() for x in args.allow.split(",") if x.strip())
    try:
        policy = SecurityPolicy(granted_capabilities=grants)
    except ValueError as exc:
        raise SystemExit(f"CAN izin hatası: {exc}") from exc

    vm = Interpreter(policy=policy, filesystem_root=args.sandbox)
    if not args.file:
        print("CAN 0.73.0 | Çıkmak için Ctrl+C")
        while True:
            try:
                line = input("can> ")
                if line.strip():
                    vm.run(line)
            except (KeyboardInterrupt, EOFError):
                print("\nGörüşürüz!")
                break
            except CANError as exc:
                print("CAN Hatası:", exc)
        return

    try:
        source = Path(args.file).read_text(encoding="utf-8")
        run_program(source, grants=grants, sandbox=args.sandbox, engine=args.engine,
                    root=Path(args.file).resolve().parent)
    except (OSError, CANError) as exc:
        raise SystemExit(f"CAN Hatası: {exc}") from exc


if __name__ == "__main__":
    main()
