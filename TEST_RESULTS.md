# Test sonuçları (2.18.21)

2.18.21: tam takım v86 ve nasm ile koşuldu: 1182 test, 0 hata, 20 atlandı (unicorn, pefile, pyfatfs kurulu değil). Turda tests/test_multitask.py 2 hata verdi (`run_x86` modülü denetlemeden okuyordu); düzeltildi, o dosya ve native testleri yeniden koşuldu. Yeni: tests/test_x86_girdi_dosya.py, tests/test_x86_kapanis.py. Gerçek donanımda ve Tk penceresinde denenmedi.
2.18.20: tam takım v86 ve nasm ile koşuldu: 1165 test, 0 hata, 20 atlandı (unicorn, pefile, pyfatfs kurulu değil). Yeni: tests/test_can19_regression.py; tests/chatgpt/ büyüdü. Gerçek donanımda ve Tk penceresinde denenmedi.
2.18.19: tam takım v86 ve nasm ile koşuldu: 1151 test, 0 hata, 20 atlandı (unicorn, pefile, pyfatfs kurulu değil). Yeni: tests/test_yazim_kolayliklari.py; tests/test_x86_yapilar.py büyüdü. Gerçek donanımda ve Tk penceresinde denenmedi.
2.18.18: tam takım v86 ve nasm ile koşuldu: 1139 test, 0 hata, 20 atlandı (unicorn, pefile, pyfatfs kurulu değil). Yeni: tests/test_dil_eksikleri.py, tests/test_chatgpt.py; tests/test_x86_yapilar.py büyüdü. Gerçek donanımda ve Tk penceresinde denenmedi.
2.18.17: tam takım v86 ve nasm ile koşuldu: 1106 test, 0 hata, 20 atlandı (unicorn, pefile, pyfatfs kurulu değil). Yeni: tests/test_pycode.py (10 test), tests/test_bellek_haritasi.py. Gerçek donanımda ve Tk penceresinde denenmedi.
2.18.16: tam takım v86 ve nasm ile koşuldu: 1085 test, 0 hata, 18 atlandı (unicorn, pefile, pyfatfs kurulu değil). Yeni: tests/test_x86_yapilar.py (22 test), tests/test_os_kodlama.py (v86). Gerçek donanımda denenmedi.
2.18.15: tests/test_stdlib_gemini.py 27 test (21 modül, 25 ders, 7 örnek oyun/program), ilgili testler geçti, tam takım çalıştırılmadı;
2.18.14: tests/test_stdlib_gemini.py 14 test (14 modül), ilgili testler geçti, tam takım çalıştırılmadı;
2.18.13: tests/test_turkpy.py 44 test, ilgili testler geçti, tam takım çalıştırılmadı; 2.18.12: tests/test_turkpy.py 40 test, ilgili testler geçti, tam takım çalıştırılmadı; 2.18.11: tests/test_turkpy.py 34 test (web sunucusu gerçek, form sahte tkinter), ilgili testler geçti, tam takım çalıştırılmadı; 2.18.10: tests/test_turkpy.py 26 test (C++/Rust g++/rustc ile çalıştı), ilgili testler geçti, tam takım çalıştırılmadı; 2.18.9: tests/test_turkpy.py 18 test (JS/HTML dahil), ilgili testler geçti, tam takım çalıştırılmadı; 2.18.8: +12 test (tests/test_turkpy.py), ilgili 53 test geçti, tam takım çalıştırılmadı; 2.18.7: 991 test (+1 kurtarma kapatma testi); 2.18.6: 990 test; 133 atlandı (v86), 3 hata yalnızca v86 kurulu olmadığı için (disk_guvenlik). Yeni: tests/test_belge.py, Studio arayüz duman testleri (sahte tkinter).

2.18.5: 2.18.4 tam testine ek olarak ilgili test dosyaları (studio, baslangic, pencere, yardimci, sablon, yapay) geçti; tam paket yeniden koşulmadı (yalnızca Studio/pencere renk ve metinleri değişti). 2.18.4 tam sonuç: 966 test, 3 hata v86 yok diye.

2.18.4: 966 test; 133 atlandı (v86), 3 hata yalnızca v86 kurulu olmadığı için (disk_guvenlik). Yeni: tests/test_studio_arayuz.py (sahte tkinter), tuval/oyun/Studio çekirdeği testleri.

2.18.3: 950 test; 133 atlandı (v86), 3 hata yalnızca v86 kurulu olmadığı için (disk_guvenlik). Yeni: tests/test_baslangic.py.

2.18.2: 937 test; 133 atlandı (v86), 3 hata yalnızca bu kutuda v86 kurulu olmadığı için (disk_guvenlik). Yeni: tests/test_pencere.py (10 test).

2.18.1: 927 test; 133 atlandı (v86 gerektirenler), 3 hata yalnızca bu kutuda v86 kurulu olmadığı için (tests/test_disk_guvenlik, çekirdek 2.18.0 ile aynı). Yeni: tests/test_yapay_dosya.py (5 test), yardımcı kütüphane denetimleri.

Command: `python -m unittest discover -s tests -v`
Environment: Linux, Python 3.13 (this build). Windows was not run for 0.100.0 by this build; the CI workflow is unchanged.

Result: **823 run, 823 passed, 0 failed, 0 skipped** (v86 emulator and nasm were available; boot tests skip themselves without them)

| Module | Tests |
|---|---|
| test_acceptance | 7 |
| test_anonymous_functions | 9 |
| test_break_continue | 11 |
| test_builtin_rules | 3 |
| test_builtins | 7 |
| test_bytecode | 8 |
| test_bytecode_format | 16 |
| test_calls_on_results | 4 |
| test_cli_bytecode | 4 |
| test_closures | 8 |
| test_console_encoding | 1 |
| test_console_input | 5 |
| test_contains | 3 |
| test_decimal_input | 4 |
| test_decision_examples | 3 |
| test_decisions_present | 2 |
| test_docs_examples | 2 |
| test_dominance | 6 |
| test_engine | 8 |
| test_example_apps | 1 |
| test_filesystem | 14 |
| test_fixed_ints | 20 |
| test_for_each | 9 |
| test_fs_syscalls | 12 |
| test_function_values | 9 |
| test_fuzz | 5 |
| test_hardware | 16 |
| test_allocator | 8 |
| test_apps | 27 |
| test_guide | 3 |
| test_os_language | 12 |
| test_os_graphics | 10 |
| test_desktop | 8 |
| test_disk | 16 |
| test_kernel | 23 |
| test_ramfs | 8 |
| test_imports | 10 |
| test_infer | 10 |
| test_integer_input | 4 |
| test_ir | 29 |
| test_lazy_sandbox | 1 |
| test_list_mutation | 6 |
| test_list_params | 11 |
| test_lists | 14 |
| test_location | 9 |
| test_lower | 25 |
| test_maps | 15 |
| test_migration | 9 |
| test_modules | 9 |
| test_nested_else | 1 |
| test_nested_lists | 9 |
| test_parity | 3 |
| test_project | 9 |
| test_prompt | 4 |
| test_records | 39 |
| test_results | 24 |
| test_rules | 4 |
| test_runtime | 22 |
| test_starts_ends | 2 |
| test_statement_lines | 3 |
| test_structure | 2 |
| test_syscall | 8 |
| test_text | 9 |
| test_text_case | 3 |
| test_text_indexing | 5 |
| test_toplevel | 9 |
| test_trim | 2 |
| test_tutorial | 1 |
| test_tutorial_errors | 1 |
| test_tutorial_input | 1 |
| test_typecheck | 8 |
| test_typing_parity | 6 |
| test_x86 | 15 |
| test_wasm | 29 |
| test_wasm_maps_results | 23 |
| test_wasm_equality | 9 |
| test_wasm_memory | 13 |
| test_wasm_text_functions | 33 |

Deep fuzzing: `CAN_FUZZ_FACTOR=60 python -m unittest discover -s tests` passes (all 605 tests, 378 s). Besides the 0.88.0 programs (1,800 random programs over text, lists and records, and 2,400 over maps and results), it now runs the whole Unicode range through `büyük_harf` and `küçük_harf` against Python (about 1.1 million code points on their own), every white-space code point and its neighbours through `kırp`, about 54,000 random doubles against `repr`, and 60 batches of 120 random text-expression trees; each matches the VM, and every program that ends normally leaves nothing on the heap.

Mutants checked for 0.92.0 (each fails the suite, then restored): missing 32-bit address check, hosted memory limit off by one, byte index limit off by one, surrogate range one short, three-byte UTF-8 limit, ASCII test of `bellek_metin` (only the top bit may be set), range end of `bellek_metin`, width check of written values.

Mutants checked for 0.91.0 (each fails the suite, then restored): product carry in the high word (both cases, found only after adding products near 2^64), signed-division sign fix, negative-product limit 2^63, subtraction without borrow, remainder fix-up for mixed signs, arithmetic shift right made logical, shift count limit, signed byte/short wrapping, boolean text swapped. The first run of the product-carry mutants survived; tests for products around 2^63 to 4·2^63 were added until they failed. The 64-bit shift path was dead code (shifts exist only for types up to 32 bits) and was removed. Deep fuzzing at factor 30 passes.

Mutants checked for 0.90.0 (each fails the suite, then restored): missing negation for `!=` (3 failures); float comparison always true (1); map value check skipped (1); missing key accepted (1); list length not compared (1); quote choice of `repr` (1). Deep fuzzing at factor 60 passes.

Mutants checked for 0.89.0 (each fails the suite, then restored): prefix check not limited to the start (3 failures); suffix check not limited to the end (2); longer second text not refused (3); white space range U+001C to U+0020 shortened (2); U+2000 to U+200A shortened (1); four-byte width wrong (3); character count counts continuation bytes (4); ASCII shortcut test inverted in the character index (6); index checked against the byte length (1); out-of-range message swapped between integer and float (11); out-of-range treated as "not a number" (11); float notation switch at 1e17 (2) and at 1e-5 (2); no final sigma (2); final sigma ignoring the letter after (2); `True` and `False` swapped (2); memory pages not sized for literals (1); `metin[i]` result retained twice (7); trim skipping by one byte (3); lower case using the upper table (8); text over 128 characters accepted (1); search loop stopping one position early (6); `metin_yap` of a text without its reference (1, after adding a test that uses a heap text). One mutant was equivalent (the host's own `I`/`İ` replacement before lowering, because the table already holds it) and the code was removed.

Mutants checked for 0.88.0 and earlier: see `CHANGELOG.md`.

Not tested: CAN Studio GUI, native binaries (not implemented), Windows for this release.

Mutants checked for 0.93.0 (each fails the suite, then restored): sign extension of a 64-bit right shift by 32 or more, the 32-bit boundary of the shift (33 instead of 32), constant inlining without the single-declaration/never-assigned rule.

Boot checks (v86 only, not QEMU, not real hardware): a `yazdır` program, a CAN trap (`PANIK:`), a program that writes the screen and serial port itself, memory above 8 MiB, and the kernel in `kernel/` (serial and screen output compared byte for byte).

Keyboard check 0.101.0: v86 typed text with shift, raw backspace scancodes; VM scripted scancodes; stuck-bit RAM.

Shell check 0.101.0: 14-line scripted session in v86, same shell on the VM with scancodes; four mutants of address/value/digit checks fail the suite.

Allocator check 0.101.0: random scripts against a Python model on the VM and natively; mutants of split threshold, rounding mask, merging and the fit comparison fail the suite.

File system check 0.101.0: random scripts against a Python dict on the VM and natively, limits, atomic failure, leak check, seven mutants fail the suite; shell session in v86.

Disk check 0.101.0: ATA driver and saved file system on the simulated disk and across two v86 boots; eleven bad images refused; mutants of validation, checksum, length, LBA split and flush fail the suite.

Desktop check 0.101.0: drawing clipping, palette, mouse packet decoding on the VM; drag, focus and typing in v86 with a frame read-back; mutants of the clip test and the y direction fail the suite.

**2.11.0 note:** full run of the merged tree (2.8.1 base): 857 tests, 852 passed; the 5 failures are the wall-clock-bound graphics tests in tests/test_os_graphics.py, which also fail on the unmodified 2.8.1 tree when the machine is loaded and pass on a quiet machine. Real hardware untried.

**2.11.0 note:** full run: 890 tests, 886 passed; the 4 failures are wall-clock-bound v86 tests (graphics/language/programs) that pass individually on a quiet machine except tests/test_os_graphics.py::test_back_to_text_mode, which also fails on unmodified trees when the machine is loaded. Real hardware untried.

**2.11.0 note:** additive change on 2.10.0 (full suite 886/890 there). On this tree only the affected modules were run: guide, decisions, network, e1000, rtl8169, kernel, gui, ahci, nvme (all OK). Real hardware untried.
