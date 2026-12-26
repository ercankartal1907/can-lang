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

# CAN 2.11.0

**One language, every platform.** CAN is an experimental bilingual (Turkish/English) programming language. It began as the OMNIX 0.4 prototype, renamed to CAN. A program is parsed, type checked and lowered to a typed, verified intermediate representation (CAN IR), then run on a stack bytecode VM, compiled to a `.canbc` file, or compiled to WebAssembly. Programs outside the lowered subset run on the tree interpreter. Each feature starts as a decision record in `docs/decisions/`; the full history is in `CHANGELOG.md`.

## Status
- Working: bilingual interpreter, AST type checker, type inference, CAN IR (verifier with dominance analysis, JSON serializer, evaluator), bytecode compiler and stack VM, binary bytecode files (`.canbc`), `.canproj` projects with imports between files, capability-gated console and file API, CAN Shield limits, CLI, Tkinter IDE (CAN Studio), `can migrate`.
- Language: records, lists of records and nested lists, maps, result values, fixed-width integers, functions as values, closures and anonymous functions, for-each, `kır`/`devam`, text functions, console input. Errors report line and column.
- Engines: `can <file>` (`--engine auto`, the default) lowers the program and runs it on the VM; a program outside the lowered subset runs on the interpreter instead. `--engine interp`, `--engine vm` and `--engine wasm` force one engine. The REPL and CAN Studio use the interpreter.
- WebAssembly (`--engine wasm`, needs node): numbers, lists, text and the text functions, records, maps and results. Not yet: closures, `metin_yap` of lists, records, maps and results, input and file calls, equality of lists, records and maps, empty lists. Memory is freed with reference counts (0.87.0).
- Not built yet: native back ends (Windows/Linux machine code), ABI, HAL, network API, concurrency, CAN OS. See `ROADMAP.md`.

## Language
- Keywords in Turkish and English: `değişken/let`, `yazdır/print` (also `yaz`), `eğer/if`, `değilse/else`, `iken/while`, `her/for` with `içinde/in`, `kır/break`, `devam/continue`, `fonksiyon/fn`, `döndür/return`, `kayıt/record`, `içe_aktar/import`, `son/end`, `doğru/true`, `yanlış/false`, `ve/and`, `veya/or`, `değil/not`, `boş/null`
- Failures as values: `sonuç[T]` with `tamam`, `hata`, `başarılı`, `değer`, `hata_metni`, `tam_dene`, `ondalık_dene` (docs/decisions/0020)
- Types: `tam/int`, `ondalık/float`, `metin/text`, `mantıksal/bool`, `u8 u16 u32 i8 i16 i32`, `liste[T]`, `sözlük[K, V]`, `sonuç[T]`, `işlev(T): R`, and your own records (`kayıt/record`)
- Typed functions: `fn topla(a: tam, b: tam): tam` with `döndür a + b`
- For-each over lists: `her x içinde xs ... son` (or `for x in xs ... end`).
- Lists with zero-based indexing, `if/else` (with or without `else`), `while`, functions, `return`
- Built-ins: `uzunluk/len`, `metin_yap/to_string`, `tam_sayı/to_int`, `ondalık_sayı/to_float`, `tür/type_of`; text: `büyük_harf/upper`, `küçük_harf/lower` (Turkish rules), `içerir/contains`, `kırp/trim`, `başlar/starts`, `biter/ends`, `metin[i]`; input: `satır_oku/read_line`, `tam_oku/read_int`, `ondalık_oku/read_float`, `istem/prompt` (need `console.read`); files: `dosya_oku`, `dosya_yaz`, `dizin_listele` (need the `filesystem.*` grants). All of them lower.

## Native x86 back end (0.91.0)
`--engine native` compiles CAN IR to 32-bit x86 assembly (NASM), links it with `ld` and runs it as a Linux program; it is the first step towards an operating system written in CAN. Integers (64-bit on a 32-bit machine), booleans, fixed-width integers, text, functions and loops work with the VM's traps and messages. Floats, lists, records, maps, results and closures are refused with an error. The same generator will target a freestanding kernel image (decision 0033). Needs `nasm` and `ld` and a kernel that runs 32-bit programs.

## Hardware access (0.92.0)
For kernels: `bellek_oku8/16/32`, `bellek_yaz8/16/32`, `port_oku8/16/32`, `port_yaz8/16/32`, `bellek_metin`, `bayt_al`, `bayt_say`, `kod_metin` (decision 0034), guarded by the capabilities `hardware.memory` and `hardware.port`. The VM runs them on a simulated machine (`can/ir/machine.py`: RAM, serial port, keyboard, text screen) so kernel code can be tested without booting; native code uses the real instructions. Integer literals may be hexadecimal (`0xB8000`) or binary (`0b1010`). Run with `can --engine vm --allow hardware.memory,hardware.port file.can`.

## CAN OS: freestanding kernel (0.93.0)
`can build prog.can --target bare -o disk.img` makes a bootable 1.44 MB floppy image (BIOS boot sector, 32-bit protected mode, no operating system underneath); `can emulate disk.img --screen` boots it in the v86 emulator (`tools/setup_v86.sh` installs it) and shows the serial output and the text screen. `kernel/` holds the first kernel written in CAN: its own COM1 and VGA drivers and a RAM test. **Automated checks use v86 only; the person also reported booting 0.97.0 in QEMU 12.11.0 on Windows (not run by this build); real hardware is untried**; since 0.94.0 it reads the keyboard (polling) and since 0.95.0 boots into a small shell (`yardim` lists the commands); since 0.96.0 it has a memory allocator (`ayir`, `birak`, `yigin`); since 0.97.0 it has a file system in RAM (`dosya`, `goster`, `dizin`, ...) that `kaydet`/`yukle` can store on an IDE disk (0.98.0, checked on an emulated disk across two boots); there are no interrupts yet. Top-level `let`s bound to a literal and never assigned are constants that functions can read (VM, native and WASM; not the tree interpreter). Decision 0035.

## Programs inside the OS (0.102.0)
In the shell: `duzenle p`, type lines, end with a single `.`, then `calistir p`. Example:

    i = 1
    while i <= 5
      yaz "kare ", i * i
      i = i + 1
    end

The interpreter (`kernel/yorumlayici.can`) is a small CAN subset, see `docs/decisions/0043-programs-in-the-os.md`. Interrupts, timer and tasks (0.101.0): `kernel/gorev.can`, decision 0042.

## Editor and calculator (0.104.0)
`edit p` opens a full-screen editor: arrow keys, Home/End, PgUp/PgDn, Delete, Backspace, Enter. ESC saves and leaves, F5 saves and runs the program, F10 leaves without saving. `hesap 2 + 3 * 4` prints `= 14`; `hesap x = 7` keeps a variable; `hesap` alone asks for lines until an empty one. Decision 0045.

## Functions, arrays and text in the OS (0.105.0)
Programs written inside the OS can now use functions, arrays and text:

    fn sirala(a)
      n = uzunluk(a)
      i = 0
      while i < n
        j = 0
        while j < n - 1 - i
          if a[j] > a[j + 1]
            t = a[j]
            a[j] = a[j + 1]
            a[j + 1] = t
          end
          j = j + 1
        end
        i = i + 1
      end
      return a
    end
    yaz "adin?"
    ad = oku()
    yaz "merhaba " + ad, sirala([5, 2, 9, 1])

Built-ins and limits: decision 0046. Since 0.106.0 also `for x in a` / `for i in 10`, `break`, `continue`, and files: `dosya_yaz("not", "merhaba")`, `dosya_oku("not")`, `bol`, `bul`, `rastgele` (decision 0047).

## Games and example apps (0.107.0)
`ornekler` writes example programs to `ornek/`; `calistir ornek/yilan` starts a snake game written in the in-OS language (arrow keys, q quits). Programs can draw with `ciz(satir, sutun, "metin", renk)`, read keys with `tus()` and sleep with `bekle(ms)`. Decision 0048.

ESC stops a running program; the up/down arrows recall earlier commands (0.108.0, decision 0049).

`kopyala`, `tasi`, `saat` and `bilgi` (0.109.0, decision 0050).

With a disk attached (QEMU: `-hda disk.img`), saved files are loaded at boot and a root program named `baslat` runs by itself (0.110.0, decision 0051).

Libraries: put functions in a file and write `kullan "dosya"` at the top of a program (0.117.0, decision 0058).

Library: `sirala([3, 1, 2])`, `birlestir(d, ", ")`, `degistir(s, "a", "b")`, `karekok(81)`, `dosya_listesi()` (0.116.0, decision 0057).

File manager: `dosyalar` (0.115.0, decision 0056).

Memory game: `ornekler` then `calistir ornek/hafiza` (0.121.0, decision 0062): a-p open cards.
Minesweeper: `ornekler` then `calistir ornek/mayin` (0.122.0, decision 0063): wasd move, space opens, f flags.
2048: `ornekler` then `calistir ornek/2048` (0.123.0, decision 0064): wasd slide tiles.
- ACPI kapatma ve NVMe disk, 2.11.0.
- SATA (AHCI) disk, 2.11.0: yeni PC'lerde `kaydet` için.
- USB klavye ve fare (xHCI, 2.11.0): kernel/usb.can; UEFI + BIOS USB bellekten açılış (2.4–2.5).
- Tab tamamlama (2.1): komut ve dosya adı; çekirdek artık 1 MB üstünde
- Ağ (2.0): programlar için `indir(ad, yol)`, örnek `web`
- Ağ (1.9): `http AD [YOL]` (TCP, HTTP/1.0)
- Yüksek çözünürlük (1.8): `grafik(0, 800, 600)` (VBE), örnek `genis`
- Ağ (1.7): `dhcp`, `dns AD`, `ping AD` (UDP, DNS, DHCP)
- Ağ (1.6): `ag`, `ping A.B.C.D` (NE2000, ARP, ICMP); QEMU: `-nic user,model=ne2k_isa`
Profiling: `tools/profile_os.py` (2.11.0, decision 0074).
Big files and library (2.11.0, decisions 0072).
Text tools: `ara`, `say` (2.11.0, decision 0071).
Up to 128 files (2.11.0, decision 0070).
Safe save: two slots (2.11.0, decision 0069).
Guide: `docs/CAN_OS_KILAVUZ.md` (2.11.0, decision 0066).
System: `sinama` self-test, `surum`, `kapat`, `yeniden` (2.11.0, decision 0065).

Tic-tac-toe: `ornekler` then `calistir ornek/xo` (0.120.0, decision 0061): keys 1-9 place X.

Language guide: type `dil` in the OS for a short reference of the in-OS language (0.119.0, decision 0060).

Brick game: `ornekler` then `calistir ornek/tugla` (0.118.0, decision 0059): arrow keys move the paddle, any other key serves the ball, q quits.

Sound: `ses(440, 200)` plays 440 Hz for 200 ms (0.114.0, decision 0055). Try `calistir ornek/piyano`.

Mouse: `fare_x()`, `fare_y()`, `fare_tus()`; flicker-free drawing with `grafik(1)` and `goster()` (0.113.0, decision 0054). Try `calistir ornek/boya`.

Graphics: `grafik()`, `kutu(10, 10, 50, 30, 4)`, `dolu_daire(160, 100, 20, rgb(255, 0, 0))`, `yazi(8, 8, "merhaba", 15)` (0.112.0, decision 0053). Try `ornekler` then `calistir ornek/resim`.

Dictionaries: `d = {"ad": "can"}`, `d["yas"] = 3`, `for k in d`, `anahtarlar(d)` (0.111.0, decision 0052).

## Desktop (0.100.0)
`can build kernel/masaustu_ana.can --graphics -o desk.img` and `can emulate desk.img` give a graphical desktop (VGA 320x200): mouse, three draggable windows, typing, the file list. Verified in v86 only; see decision 0041.

## WebAssembly back end (0.83.0 to 0.90.0)
`--engine wasm` compiles numbers (including fixed-width integers), lists (of numbers, text, records or lists), text, records, maps and results to a WebAssembly binary written by `can/native/wasm.py`, with no external toolchain, and runs it under node. Output and trap messages match the VM. Maps (0.88.0) are insertion-ordered tables of up to 10,000 entries with a linear lookup; results hold a value or an error text; `tam_dene` and `ondalık_dene` parse on the host with the same rules as the VM. Text functions (0.89.0): `içerir`, `başlar`, `biter`, `kırp`, `metin[i]` (and `for c in metin`) run inside the module; `büyük_harf`, `küçük_harf` (with the case tables of the Python that compiles), `metin_yap` of numbers and `tam_sayı`/`ondalık_sayı` of a text go through the node host. Containers (0.90.0): `==`/`!=` on lists, records, maps and results and `metin_yap` of them go through two host functions that read the type table. Refused with an error: closures, system calls other than printing, empty lists. There is no step limit (a 30 s process timeout instead), and memory is freed with reference counts: a value goes back to a size-class free list right after its last use, so long loops that copy lists, records or text no longer run out of memory; live data is capped at 256 MiB. See `docs/decisions/0025-wasm-backend.md` to `0032-wasm-equality-and-container-text.md`; the native back end is `0033-native-x86-backend.md`.

## Modules (0.82.0)
Imported files can carry records and constants; names starting with `_` are private. See `docs/decisions/0024-modules.md`.

## Maps (0.81.0)
`sözlük[metin, tam]`, `{"a": 1}`, `d[k]`, `anahtar_var`, `anahtarlar`; see `docs/decisions/0023-maps.md`.

## Lists of records and nested lists (0.80.0)
`liste[Nokta]`, `liste[liste[tam]]`; see `docs/decisions/0022-lists-of-records-and-nested-lists.md`.

## Fixed-width integers (0.79.0)
`u8 u16 u32 i8 i16 i32`, bytes as `liste[u8]`, checked conversion `u8(x)` / `tam_sayı(x)`, trapping arithmetic, bit functions `bit_ve`, `bit_veya`, `bit_özel`, `bit_değil`, `sola_kaydır`, `sağa_kaydır`. See `docs/decisions/0021-fixed-width-integers.md`.

## Records (0.77.0)
```
kayıt Nokta
    x: tam
    y: tam
son
değişken p = Nokta(3, 4)
p.x = 10            # p is a new record; copies of the old one keep their value
yazdır(p)           # Nokta(x: 10, y: 4)
```
Fields are `tam`, `ondalık`, `mantıksal`, `metin`, fixed-width integers, lists (including lists of records and nested lists), maps, or a record declared earlier, so a record cannot contain itself. Records compare with `==`/`!=` and have no ordering. Records can be declared in imported files. See `docs/decisions/0019-records.md`, `0022` and `0024`.

## Bytecode and `.canbc` files
```bash
python -m can compile prog.can -o prog.canbc   # lower, compile, write binary bytecode
python -m can prog.canbc                       # decode, verify, run on the VM
```
A `.canbc` file starts with `CANB` and a format version. Decoding treats the file as untrusted and always runs the bytecode verifier. A program outside the lowered subset cannot be compiled, and no file is written. From Python:
```python
from can.lower import lower_source
from can.bytecode import compile_module, VM, disassemble

cm = compile_module(lower_source(src))
print(VM(cm).call("fib", [20]))   # 6765
print(disassemble(cm))
```

## List element assignment
```
let xs = [0, 0, 0]
xs[1] = 5      # xs is a new list; other variables holding the old one keep it
```

## List types
```
fn toplam(xs: liste[tam]): tam
    ...
end
```
Element types: `tam`, `ondalık`, `mantıksal`, `metin` (or `int`, `float`, `bool`, `text`), fixed-width integers, records (`liste[Nokta]`), other lists at any depth (`liste[liste[tam]]`) and maps. All elements share one type. A list cannot hold results or functions, and `l[i][j] = v` / `l[i].x = v` are not available: build the inner value, then assign `l[i] = ...`.

## Types
Parameter and return types are optional. Without them, CAN infers the type from the call sites (and from returned values). If the call sites disagree, that is a type error. A function that is never called has no inferred type.

## Lowering to CAN IR
```python
from can.lower import lower_source
from can.ir import IREvaluator, dumps

module = lower_source(open("fib.can", encoding="utf-8").read())
print(IREvaluator(module).call("fib", [10]))   # 55
print(dumps(module))                            # verified JSON IR
```
Type rules at lowering time: parameter and return types are declared or inferred from call sites. `/` is for floats only. Variables declared inside an `if` or `while` cannot shadow outer ones. Functions cannot read top-level variables and must be defined before top-level code calls them. Expressions without calls are evaluated eagerly; `ve`/`veya` whose right side calls a function short-circuit, like the interpreter.

## CAN Shield 0.91.0
- Default-deny capabilities: `console.read`, `filesystem.read`, `filesystem.write`, `filesystem.list`, `network.connect`, `process.spawn`, `device.*`
- Printing needs `console.write`. Lowered modules declare it. The CLI grants it by default; the library grants nothing.
- `can.permissions.json` declares requests only. It never grants anything. Grants come from `--allow` or the Studio **İzinler** button.
- File built-ins are sandbox-rooted, UTF-8 only, size-limited, and reject `..`, absolute/drive paths, symlinks and hard links.
- Resource budgets on source size, tokens, parse depth, steps, call depth, integer/string/list size, output size.

## CAN IR 1
- Module, function, basic block, instruction, typed operands (`VarRef`, `FuncRef`, `BlockRef`, `Literal`, `TypeOperand`), constants, capability declarations.
- Types: scalars, fixed-width integers, `array`, `struct`, `map`, `result`, `function`.
- Instructions: `const`, `phi`, arithmetic, comparisons, `and`/`or`/`not`, `int_cast` and bit operations, lists (`list_make`, `list_get`, `list_set`, `len`), records (`record_make`, `record_get`, `record_set`), maps (`map_*`), results (`result_*`, `try_int`, `try_float`), conversions and text operations, `make_closure`, `call`, `call_value`, `syscall`, `branch`, `conditional_branch`, `return`.
- Verifier (`can.ir.validate_module`): terminators, operand types and counts, SSA with dominance, phi placement and predecessors, undefined values, constant division by zero, integer overflow of literals, call arity and types, branch targets, known capabilities.
- Serializer (`can.ir.dumps` / `loads`): versioned JSON (`"format": "can-ir"`), rejects NaN/Infinity and bool-as-integer, runs the verifier on load.
- Migration registry hook for future IR versions. Only version 1 exists.

## Migration from OMNIX
```bash
python -m can migrate path/to/OMNIX_0.4 path/to/CAN_project
```
Copies a project into a new directory and never changes the source. Renames `*.omnix` to `*.can`, `omnix.permissions.json` to `can.permissions.json` (format converted), `.omnix_sandbox` to `.can_sandbox`. Program text is copied byte for byte. The tool warns about files that still mention OMNIX.

## Run
```bash
python -m can examples/merhaba_tr.can           # auto: VM if the program lowers, else interpreter
python -m can examples/can_features.can --engine vm
python -m can examples/acceptance/wasm_kayit.can --engine wasm   # needs node
python -m can examples/hello_en.can
python -m can examples/can_features.can
python -m can examples/security_demo.can
python -m can examples/filesystem_demo.can --sandbox ./.can_sandbox --allow filesystem.write,filesystem.read,filesystem.list
python -m can compile examples/can_features.can -o features.canbc
python -m can features.canbc      # run verified bytecode
python -m can demo.canproj        # run a project (its entry file, sandboxed)
python -m can              # interactive mode
python -m can.studio       # CAN Studio (Tkinter)
```
Requirements: Python 3.10+. Tkinter for CAN Studio.

## Tests
```bash
python -m unittest discover -s tests -v
```

## Important limitation
CAN 0.101.0 is a Python-hosted prototype. It is not a kernel sandbox or antivirus, and not yet a bootable OS (a native 32-bit back end exists since 0.101.0; the kernel does not). Path checks reduce common escapes but do not remove every host-level race. Do not run untrusted code on the assumption that it is isolated from the host. See `SECURITY_ARCHITECTURE.md`.
