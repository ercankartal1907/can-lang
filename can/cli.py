"""Command-line runner for CAN 2.18.21. Subcommand: `can migrate <old> <new>`."""
import argparse
import sys
from pathlib import Path

from .engine import ENGINES, PROGRAM_STEPS, run_program
from .runtime import Interpreter, CANError
from .errors import shown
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


BARE_GRANTS = frozenset({"console.write", "hardware.memory", "hardware.port", "hardware.cpu"})


def _load_module(path, grants):
    """The lowered module of a .can file or a .canproj project, with the grants it asks for."""
    from .engine import load_program
    from .lower import lower_statements
    path = Path(path)
    root = path.resolve().parent
    if path.suffix == ".canproj":
        from .project import load_project
        project = load_project(path)
        path, root = project.entry, project.root
    return lower_statements(load_program(path.read_text(encoding="utf-8"), root))


def _build_main(argv):
    """can build <dosya.can|.canproj> --target bare|linux -o <çıktı>: native x86 back end (0.91.0, 0.101.0)."""
    import tempfile
    import shutil
    parser = argparse.ArgumentParser(prog="can build")
    parser.add_argument("source")
    parser.add_argument("--target", choices=["bare", "linux"], default="bare",
                        help="bare: önyüklenebilir disket görüntüsü; linux: Linux ELF32")
    parser.add_argument("-o", "--output", required=True)
    parser.add_argument("--allow", default="", help="Ek izinler")
    parser.add_argument("--graphics", action="store_true", help="bare: ekranı VGA 320x200x256 grafik moduna al")
    args = parser.parse_args(argv)
    base = BARE_GRANTS if args.target == "bare" else CLI_DEFAULT_GRANTS
    grants = base | frozenset(x.strip() for x in args.allow.split(",") if x.strip())
    try:
        module = _load_module(args.source, grants)
        if args.target == "bare":
            from .native.bare import build_image
            data = build_image(module, grants, graphics=args.graphics)
            Path(args.output).write_bytes(data)
        else:
            from .native.x86 import build_linux
            with tempfile.TemporaryDirectory() as tmp:
                shutil.copyfile(build_linux(module, grants, tmp), args.output)
            Path(args.output).chmod(0o755)
    except (OSError, CANError) as exc:
        print("CAN Hatası:", exc)
        return 1
    print(f"{args.target}: {Path(args.output).stat().st_size} bayt -> {args.output}")
    return 0


def _emulate_main(argv):
    """can emulate <disket.img> [--seconds N] [--until METİN]: boot an image in the v86 emulator."""
    from .native.emulate import boot
    parser = argparse.ArgumentParser(prog="can emulate")
    parser.add_argument("image")
    parser.add_argument("--seconds", type=float, default=20)
    parser.add_argument("--until", default="")
    parser.add_argument("--screen", action="store_true", help="ekran metnini de yazdır")
    args = parser.parse_args(argv)
    try:
        result = boot(Path(args.image).read_bytes(), args.seconds, args.until)
    except (OSError, CANError) as exc:
        print("CAN Hatası:", exc)
        return 1
    print(result["serial"], end="" if result["serial"].endswith("\n") else "\n")
    if args.screen:
        print("--- ekran ---")
        print(result["screen"])
    print(f"[{result['reason']}, {result['ms']} ms]", file=sys.stderr)
    return 0 if result["ended"] else 2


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
        run_program(source, grants, str(project.sandbox), print, engine=args.engine, root=project.root, max_steps=PROGRAM_STEPS)
    except (OSError, CANError) as exc:
        print("CAN Hatası:", shown(exc))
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
    if len(sys.argv) > 2 and sys.argv[1] == "ne" or len(sys.argv) > 1 and sys.argv[1] in ("yardim", "yardım", "oner", "öner", "kontrol", "tamamla", "yaz"):
        from .yardimci import yardim_main
        raise SystemExit(yardim_main(sys.argv[1:] if sys.argv[1] != "ne" else ["oner"] + sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] in ("yeni", "new"):
        from .sablon import main as sablon_main
        raise SystemExit(sablon_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] in ("sunucu", "web"):
        from .sunucu import main as sunucu_main
        raise SystemExit(sunucu_main(sys.argv[2:] + ["--mod", sys.argv[1]]))
    if len(sys.argv) > 1 and (sys.argv[1] in ("py", "tpy") or sys.argv[1].endswith(".tpy")):
        from .turkpy import main as turkpy_main
        raise SystemExit(turkpy_main(sys.argv[2:] if sys.argv[1] in ("py", "tpy") else sys.argv[1:]))
    _TC = {"cpp": "cpp", "rust": "rust", "cs": "cs", "csharp": "cs"}
    _TCU = {".tcpp": "cpp", ".trs": "rust", ".tcs": "cs"}
    if len(sys.argv) > 1 and (sys.argv[1] in _TC or sys.argv[1].endswith(tuple(_TCU))):
        from .turkc import main as turkc_main
        if sys.argv[1] in _TC:
            raise SystemExit(turkc_main(sys.argv[2:], _TC[sys.argv[1]]))
        raise SystemExit(turkc_main(sys.argv[1:], _TCU[[u for u in _TCU if sys.argv[1].endswith(u)][0]]))
    if len(sys.argv) > 1 and (sys.argv[1] in ("js", "html") or sys.argv[1].endswith((".tjs", ".thtml"))):
        from .turkjs import main as turkjs_main
        dil = sys.argv[1] if sys.argv[1] in ("js", "html") else ("html" if sys.argv[1].endswith(".thtml") else "js")
        raise SystemExit(turkjs_main(sys.argv[2:] if sys.argv[1] in ("js", "html") else sys.argv[1:], dil))
    if len(sys.argv) > 1 and sys.argv[1] in ("pencere", "window"):
        from .pencere import main as pencere_main
        raise SystemExit(pencere_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] in ("test", "sına"):
        from .sinama import main as sinama_main
        raise SystemExit(sinama_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "migrate":
        from .migrate import main as migrate_main
        raise SystemExit(migrate_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        raise SystemExit(_build_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "emulate":
        raise SystemExit(_emulate_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "compile":
        raise SystemExit(_compile_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1].endswith(".canbc"):
        raise SystemExit(_run_bytecode_main(sys.argv[1:]))
    if len(sys.argv) > 1 and sys.argv[1].endswith(".canproj"):
        raise SystemExit(_run_project_main(sys.argv[1:]))
    parser = argparse.ArgumentParser(
        prog="can",
        description="CAN 2.18.21 bilingual capability-secured language runner",
    )
    parser.add_argument("file", nargs="?", help=".can dosyası")
    parser.add_argument("--version", action="version", version="CAN 2.18.21")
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
        print("CAN 2.18.21 | Çıkmak için Ctrl+C | ?istek yazarsan yardım ederim, örn: ?asal sayı bul")
        while True:
            try:
                line = input("can> ")
                if line.strip().startswith("?"):
                    from .yardimci import oner_metni, tamamla, yapay_zeka
                    soru = line.strip().lstrip("?").strip()
                    if soru.startswith("ai ") or soru.startswith("yz "):
                        print(yapay_zeka(soru[3:]))
                    elif soru and " " not in soru and tamamla(soru) and not soru.startswith("ne"):
                        print("olası: " + ", ".join(tamamla(soru)))
                    else:
                        print(oner_metni(soru or "yardım"))
                    continue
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
        run_program(source, grants=grants, sandbox=args.sandbox, engine=args.engine, max_steps=PROGRAM_STEPS,
                    root=Path(args.file).resolve().parent)
    except (OSError, CANError) as exc:
        ipucu = ""
        try:
            from .yardimci import hata_ipucu
            ipucu = hata_ipucu(str(exc), source if "source" in dir() else "")
        except Exception:  # an error hint must never hide the real error
            pass
        raise SystemExit(f"CAN Hatası: {shown(exc)}" + (f"\n{ipucu}" if ipucu else "")) from exc


if __name__ == "__main__":
    main()
