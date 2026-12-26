# CAN OS 2.19.0 • Kaynak ve derleme

Python 3.10+ ile NASM gereklidir. Proje kökünden aşağıdaki komutları kullanın.

    python tools/surum.py
    python tools/kabul.py dist
    python tools/editor_test.py dist
    python tools/kurulum_test.py dist

İlk komut dist altında ISO, USB ve disket imajları, SHA-256 listesi ve Windows başlatıcısı üretir. Diğer komutlar QEMU x86_64 ve testler için QEMU ile gelen EDK2 dosyalarını kullanır. Kurulum sınaması kendi geçici dosyasını oluşturur. Windows’ta Python için py -3 de kullanılabilir.

Önyükleyici kaynaklarını değiştirirseniz LLVM Clang, lld-link veya ld.lld ve NASM ile önce python tools/kurulum_veri_uret.py çalıştırın. Ardından dağıtımı yeniden derleyin. Sabit sektörler kernel/kurulum_veri.can içinde bulunur. EFI ve BIOS aynı çekirdeği kullanır.

## Bu sürümde

- Oturum pencereleri, kısayollar, Türkçe arayüz, saat yenilemesi, iki adımlı silme ve sinama.tmp koruması.
- UEFI bellek haritası kontrolü, 8–9 MiB ACPI alanını boş bırakma. Editör 0x900000–0x93FFFF, kabuk deneme alanı 0x940000–0x97FFFF, sistem değişkenleri 0x980000–0x9FFFFF. Özel görev denemesi ayrı bir çekirdektir.
- ATA yazma işlemi tamamlanmadan komut gönderilmez. Veri başlıktan, kurulum verisi MBR’den önce eşitlenir.
- Derleyicide gereksiz dallar ve geri yüklemeler kaldırıldı. NASM büyük çekirdeklerde -O1 ile çalışır.
- Önceki CAN dili belgeleri, test sonuçları, karar kayıtları ve kurulum metinleri tarihsel kaynak olarak saklandı. Eski sürüm adları veya test sonuçları bu dağıtım için geçerli değildir. Güncel kullanım için BASLANGIC.md dosyasını okuyun.

## Önceki belgeler

# CAN 2.11.0 build status

**Version:** 2.11.0
**Base:** OMNIX 0.4.0 source (`OMNIX_0_4_2_.zip`), renamed to CAN in 0.1.0
**Status:** 2.11.0 — CAN OS boots (v86 in tests, QEMU 12.11.0 by the person), has a shell, RAM file system with disk save/load, editor, file manager, its own interpreted language with graphics, sound and mouse, a desktop image and 13 example programs. Real hardware is untried.

## Verified in this build (Linux, Python 3.13)
- `python -m unittest discover -s tests -v`: 823/823 passed, 0 skipped. Details in `TEST_RESULTS.md`.
- `python -m compileall`: passed.
- Examples under `python -m can`: four programs exit 0. `filesystem_demo.can` exits 0 with its three grants.
- `can migrate` on the original OMNIX 0.4 tree: 21 files copied, 6 renamed, manifest converted, source untouched.
- IR evaluation matches the tree interpreter for 10 programs (loops, nested loops, recursion, floats, bools, negative modulo, void calls), and after a serialize/load round trip.
- Lowered programs print through the `console.print` syscall. Output matches the interpreter with the grant, and traps without it.
- Bytecode VM matches the IR evaluator and the interpreter on the same 10 programs, and on a parallel phi swap.
- Acceptance programs in `examples/acceptance/` run on the interpreter, on `auto` and as encoded, decoded and verified `.canbc` bytecode on the VM. The eight `wasm_*` programs also run on `--engine wasm`. Both are part of `test_acceptance` in the 748 above.

## Not verified
- Windows: not run in this environment. A CI workflow (`.github/workflows/test.yml`) is in the repository but has not run yet.
- CAN Studio (Tkinter): not started, so the GUI is not exercised.
- Native x86: checked against the VM by tests. The kernel image boots in the v86 emulator in the tests; a manual boot in QEMU 12.11.0 on Windows was reported for 0.97.0; real hardware is untried.
- Symlink and hard-link tests are skipped on hosts that disallow them (none skipped here).
- Filesystem checks rely on the sandbox adapter. Its race-condition limits (see SECURITY_ARCHITECTURE.md) apply to lowered programs too.

## Known issues
- Engines: `can <file>` runs on the VM when the program lowers, otherwise on the interpreter (`--engine auto`). Almost the whole language lowers now, including records, lists of records, nested lists, maps, results, closures and fixed-width integers. Programs that still fall back include an untyped variable that changes type, and `hata(...)` where its `sonuç[T]` type cannot be taken from a `return`, a declared `let`, an assignment or an argument. The REPL and CAN Studio always use the interpreter.
- Hardware access (0.101.0, decision 0034): memory and port functions and byte-level text helpers, capabilities `hardware.memory`/`hardware.port`. The VM uses a simulated machine; hosted native code uses a 16 MiB array; ports work only on the freestanding platform, which does not exist yet. The interpreter and WASM refuse them.
- Native x86 (`--engine native`, 0.101.0, decision 0033): 32-bit code through `nasm` and `ld`, run as a Linux program. Supports integers (64-bit via register pairs), booleans, fixed-width integers, text (bump heap that never frees), functions, loops. Refuses floats, lists, records, maps, results, closures, text functions, input and files. No register allocation, so it is slow. Needs `nasm`, `ld` and a kernel that accepts 32-bit programs. The freestanding platform for a kernel is not built yet.
- WebAssembly (`--engine wasm`): refuses closures, system calls other than printing and empty lists. Equality of lists, records, maps and results and `metin_yap` of them run since 0.101.0 (decision 0032) through host functions that read memory with the print type table. Text functions run since 0.101.0 (decision 0031): search, `kırp` and `metin[i]` inside the module, case change and number formatting on the node host. `büyük_harf`/`küçük_harf` use the case tables of the Python that compiles (only the final-sigma context test uses node's Unicode data), and `metin[i]` on non-ASCII text walks characters, so a loop over a long non-ASCII text is quadratic. Maps (up to 10,000 entries, linear lookup) and results run since 0.88.0 (decision 0030); `tam_dene` and `ondalık_dene` parse in the node harness with the VM's rules. It needs node on the PATH. It has no step limit, only a 30 s process timeout. Memory is freed with reference counts (0.87.0, decision 0029); live data is capped at 256 MiB.
- Records cannot contain themselves or each other (a field's record must be declared earlier). This is by design (decision 0019).
- Nested assignment `l[i][j] = v` and `l[i].x = v` is not available; build the inner value and assign `l[i] = ...` (decision 0022). Lists and maps cannot hold results or functions.
- Positions are the start of an expression, not the exact operator; a multi-line string reports its first line.
- Resource budgets differ between the interpreter and the VM (step budgets), so budget errors are not compared across engines.
- Filesystem checks are not free of host-level race conditions (see `SECURITY_ARCHITECTURE.md`).
- Program text containing the word "OMNIX" is left as written on purpose during migration.
