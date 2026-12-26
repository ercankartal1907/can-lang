"""Freestanding x86 platform and boot image (0.93.0, decision 0035).

`BarePlatform` plugs into the x86 code generator (`can/native/x86.py`) and produces a kernel that runs with no
operating system under it: 32-bit protected mode, flat memory, interrupts off, output on both the serial port
COM1 and the 80x25 text screen. `build_image` wraps the kernel in a boot sector and pads it to a 1.44 MB floppy
image that any BIOS PC (QEMU `-fda`, VirtualBox, v86, real hardware with a floppy or USB-floppy emulation) can boot.

Boot path: BIOS loads sector 0 at 0x7C00 (real mode) -> the boot sector reads the kernel from the floppy to
0x100000 (sector by sector through 0x8000 with BIOS int 13h, copied up with int 15h/87h), opens the A20 line, loads a flat GDT, switches to protected mode and jumps to the
kernel -> the kernel sets up its stack (0x800000 since 0.105.0; 0x90000 before), the serial port and the screen, and runs the CAN program.

Memory map: 0x100000 kernel code and data (at most 1 MB, since 2.1.0; before: 0x10000, 568 KB), 0xB8000 text screen, 0x200000 to 0x600000 heap of the
generated code (text concatenation, never freed), 0x600000 to 0x800000 stack (2 MB, grows down from 0x800000; call
depth limit 3000 on this platform, 256 elsewhere), 0x800000 and above is free for
the program's own use through `bellek_*`.
"""
from __future__ import annotations

import os
import re
import subprocess
import tempfile

from ..ir.core import CANModule
from .x86 import ADDRESS_PREFIX, X86Error, _tool, generate_assembly

KERNEL_BASE = 0x100000                  # 2.1.0: above 1 MB (the boot sector copies it with BIOS int 15h/87h), so it is no longer limited by real-mode memory
STACK_TOP = 0x800000
BOOT_STACK = 0x90000
HEAP_START, HEAP_END = 0x200000, 0x600000
FLOPPY_SIZE = 1474560
MAX_KERNEL = 0x100000          # the kernel sits at 0x100000 and the generated-code heap starts at 0x200000
EXIT_BYTE = 4                       # sent on the serial port only, after the last output: "the program has ended"


class BarePlatform:
    name = "bare"
    has_ports = True
    max_depth = 3000

    def header(self):
        return f"bits 32\norg {KERNEL_BASE}"

    def start(self, top):
        return ["kernel_start:",
                "    cli", "    cld",
                "    mov dword [serial_off], 0",
                f"    mov esp, {STACK_TOP}",
                "    call __console_init",
                f"    mov dword [heap_ptr], {HEAP_START}", f"    mov dword [heap_end], {HEAP_END}",
                "    mov dword [depth], -1",
                f"    call f_{top}",
                "    jmp __trap_exit"]

    def memory_address(self, f, width):
        f.e("mov ebx, eax")

    def memory_range(self, f):
        f.e("mov ebx, eax")

    def runtime(self):
        return r"""
__console_init:                  ; serial port 115200 8N1, then clear the screen
    mov dx, 0x3F9
    xor al, al
    out dx, al
    mov dx, 0x3FB
    mov al, 0x80
    out dx, al
    mov dx, 0x3F8
    mov al, 1
    out dx, al
    mov dx, 0x3F9
    xor al, al
    out dx, al
    mov dx, 0x3FB
    mov al, 3
    out dx, al
    mov dx, 0x3FA
    mov al, 0xC7
    out dx, al
    mov dx, 0x3FC
    mov al, 0x0B
    out dx, al
    mov edi, 0xB8000
    mov ecx, 1000
    mov eax, 0x07200720
    rep stosd
    mov dword [vga_pos], 0
    ret

__write:                         ; esi = bytes, ecx = count -> serial port and screen
    test ecx, ecx
    jz .done
.loop:
    movzx eax, byte [esi]
    inc esi
    push esi
    push ecx
    call __putc
    pop ecx
    pop esi
    dec ecx
    jnz .loop
    call __vga_cursor
.done:
    ret

__putc:                          ; al = byte (2.5.0: a PC without a serial port must not hang here: after one timeout the port is skipped)
    cmp dword [serial_off], 0
    jne __vga_put
    push eax
    push ecx
    mov dx, 0x3FD
    mov ecx, 20000
.wait:
    in al, dx
    test al, 0x20
    jnz .ready
    dec ecx
    jnz .wait
    mov dword [serial_off], 1
    pop ecx
    pop eax
    jmp __vga_put
.ready:
    pop ecx
    pop eax
    mov dx, 0x3F8
    out dx, al
    ; fall through to the screen

__vga_put:                       ; al = byte (UTF-8 bytes above 0x7F show as '?', continuation bytes are skipped)
    mov edx, [vga_pos]
    cmp al, 10
    je .newline
    cmp al, 13
    je .return
    cmp al, 8
    je .back
    cmp al, 0xC0
    jb .plain
    mov al, '?'
    jmp .put
.plain:
    cmp al, 0x80
    jae .skip
    cmp al, 32
    jb .skip
.put:
    mov ah, 0x07
    mov [0xB8000+edx*2], ax
    inc edx
    jmp .store
.newline:
    mov eax, edx
    xor edx, edx
    mov ecx, 80
    div ecx
    inc eax
    imul edx, eax, 80
    jmp .store
.return:
    mov eax, edx
    xor edx, edx
    mov ecx, 80
    div ecx
    imul edx, eax, 80
    jmp .store
.back:
    test edx, edx
    jz .skip
    dec edx
    mov word [0xB8000+edx*2], 0x0720
.store:
    cmp edx, 2000
    jb .keep
    push esi
    push edi
    mov esi, 0xB80A0
    mov edi, 0xB8000
    mov ecx, 960
    rep movsd
    mov ecx, 40
    mov eax, 0x07200720
    rep stosd
    pop edi
    pop esi
    sub edx, 80
.keep:
    mov [vga_pos], edx
.skip:
    ret

__vga_cursor:                    ; move the blinking cursor to vga_pos
    mov ecx, [vga_pos]
    mov dx, 0x3D4
    mov al, 0x0F
    out dx, al
    inc dx
    mov al, cl
    out dx, al
    dec dx
    mov al, 0x0E
    out dx, al
    inc dx
    mov al, ch
    out dx, al
    ret

__trap_show:                     ; esi = message text -> "PANIK: message" on serial and screen
    push esi
    mov esi, panic_text
    mov ecx, 7
    call __write
    pop esi
    mov ecx, [esi]
    add esi, 8
    call __write
    mov esi, newline
    mov ecx, 1
    jmp __write

__trap_exit:                     ; the program ended (or stopped): tell the outside world once, then halt
    cmp dword [serial_off], 0
    jne .halt
    mov dx, 0x3FD
    mov ecx, 20000
.wait:
    in al, dx
    test al, 0x20
    jnz .ready
    dec ecx
    jnz .wait
    jmp .halt
.ready:
    mov dx, 0x3F8
    mov al, 4
    out dx, al
.halt:
    cli
    hlt
    jmp .halt
""".split("\n")

    def interrupts(self, handlers):
        """The IDT and the handler stubs (decision 0042). `handlers` maps a vector number to the index of the CAN
        function `kesme_<vector>` (no parameters). A stub saves every register, runs the function and returns with
        `iretd`; the function has to send the end-of-interrupt itself (`port_yaz8(0x20, 0x20)`). Vectors 0-31 without
        a handler stop the kernel with a message, the others are ignored."""
        text = ["__task_switch:                   ; esi = address of the old stack pointer, ecx = the new stack pointer",
                "    push ebp", "    mov [esi], esp", "    mov esp, ecx", "    pop ebp", "    ret"]
        for vector, index in sorted(handlers.items()):
            text += [f"isr_{vector}:", "    pushad", "    cld", f"    call f_{index}", "    popad", "    iretd"]
        message = "Islemci istisnasi (kesme)"
        text += ["isr_exception:", "    cli", "    mov eax, exception_text", "    jmp __trap", "isr_ignore:", "    iretd"]
        data = ["align 4", f"exception_text: dd {len(message)}, 0", f"db '{message}'", "align 8", "idt: times 2048 db 0", "isr_table:"]
        for vector in range(256):
            data.append("dd " + (f"isr_{vector}" if vector in handlers else ("isr_exception" if vector < 32 else "isr_ignore")))
        data += ["idt_pointer: dw 256 * 8 - 1", "dd idt"]
        start = ["    xor ecx, ecx", "idt_fill:", "    mov eax, [isr_table + ecx*4]", "    mov [idt + ecx*8], ax",
                 "    mov word [idt + ecx*8 + 2], 0x08", "    mov word [idt + ecx*8 + 4], 0x8E00", "    shr eax, 16",
                 "    mov [idt + ecx*8 + 6], ax", "    inc ecx", "    cmp ecx, 256", "    jb idt_fill", "    lidt [idt_pointer]"]
        return start, text, data

    def data(self):
        return ["newline: db 10", "panic_text: db 'PANIK: '"]

    def bss(self):
        return ["section .bss", "align 8", "heap_ptr: resd 1", "heap_end: resd 1", "depth: resd 1", "vga_pos: resd 1", "serial_off: resd 1",
                "numbuf: resb 40"]


BOOT_SECTOR = r"""
bits 16
org 0x7C00
SECTORS equ %(sectors)d
start:
    cli
    xor ax, ax
    mov ds, ax
    mov es, ax
    mov ss, ax
    mov sp, 0x7C00
    sti
    mov [drive], dl
.read:
    mov bp, 4                    ; tries per sector
.try:
    mov ax, [sect]
    xor dx, dx
    mov cx, 18                   ; 18 sectors per track, 2 heads (1.44 MB floppy)
    div cx                       ; ax = track number, dx = sector within track
    mov cl, dl
    inc cl                       ; sectors count from 1
    mov dh, al
    and dh, 1                    ; head
    shr ax, 1
    mov ch, al                   ; cylinder
    mov dl, [drive]
    mov bx, 0x8000               ; every sector is read to 0x8000 first
    mov ax, 0x0201               ; read one sector
    int 0x13
    jnc .ok
    xor ax, ax                   ; reset the controller and try again
    mov dl, [drive]
    int 0x13
    dec bp
    jnz .try
.fail:
    mov si, failed
    jmp .print
.ok:
    mov ax, [destlo]             ; ...and then copied above 1 MB with BIOS int 15h function 87h
    mov [tbl + 26], ax
    mov al, [desthi]
    mov [tbl + 28], al
    mov ah, 0x87
    mov cx, 256                  ; words
    mov si, tbl
    int 0x15
    jc .fail
    add word [destlo], 512
    adc byte [desthi], 0
    inc word [sect]
    dec word [left]
    jnz .read
%(video)s
    cli
    in al, 0x92                  ; open the A20 line the fast way
    or al, 2
    and al, 0xFE
    out 0x92, al
    lgdt [gdt_pointer]
    mov eax, cr0
    or eax, 1
    mov cr0, eax
    jmp 0x08:protected
.print:
    lodsb
    test al, al
    jz .stop
    mov ah, 0x0E
    xor bx, bx
    int 0x10
    jmp .print
.stop:
    hlt
    jmp .stop
bits 32
protected:
    mov ax, 0x10
    mov ds, ax
    mov es, ax
    mov fs, ax
    mov gs, ax
    mov ss, ax
    mov esp, 0x90000
    ; Warm boots must not inherit a previous framebuffer or GUI state.
    cld
    xor eax, eax
    mov edi, 0x500
    mov ecx, (0x2000 - 0x500) / 4
    rep stosd
    mov edi, 0x980000
    mov ecx, 0x80000 / 4
    rep stosd
    jmp 0x100000
bits 16
drive: db 0
sect: dw 1                       ; next sector to read (sector 0 is this one)
left: dw SECTORS
destlo: dw 0x0000                ; where the next sector goes: 0x100000 (24-bit address, int 15h/87h reaches 16 MB)
desthi: db 0x10
tbl:                             ; int 15h/87h descriptor table: 0 dummy, 1 (BIOS), 2 source, 3 destination, 4 and 5 (BIOS)
    times 16 db 0
    dw 0xFFFF, 0x8000
    db 0x00, 0x93, 0, 0
    dw 0xFFFF, 0x0000
    db 0x10, 0x93, 0, 0
    times 16 db 0
failed: db 'CAN: disk read error', 13, 10, 0
align 8
gdt:
    dq 0
    dq 0x00CF9A000000FFFF        ; 0x08: code, base 0, limit 4 GB, 32-bit
    dq 0x00CF92000000FFFF        ; 0x10: data
gdt_pointer:
    dw gdt_pointer - gdt - 1
    dd gdt
times 510-($-$$) db 0
dw 0xAA55
"""


def _compact_asm(asm: str) -> str:
    """Elide jumps to the next label and redundant spill/reload pairs.

    Only adjacent instructions in generated flat code qualify. No flags or
    control-flow boundaries are crossed. Keep the stores for later users.
    """
    asm = re.sub(r"(?m)^    jmp (L\d+_\d+)\n(?=\1:$)", "", asm)
    asm = asm.replace("    push edx\n    push eax\n    pop eax\n    pop edx\n", "")
    return re.sub(
        r"(?m)^(    mov (dword \[ebp-\d+\]), eax\n    mov (dword \[ebp-\d+\]), edx\n)"
        r"    mov eax, \2\n    mov edx, \3\n", r"\1", asm)


def build_kernel(module: CANModule, grants) -> bytes:
    """The flat kernel binary (loaded at 0x100000) for a CAN module."""
    asm = _compact_asm(generate_assembly(module, grants, BarePlatform()))
    with tempfile.TemporaryDirectory() as tmp:
        src, out = os.path.join(tmp, "kernel.asm"), os.path.join(tmp, "kernel.bin")
        with open(src, "w", encoding="utf-8") as fh: fh.write(asm)
        # NASM 3 on Windows can take minutes optimising a megabyte of branches.
        proc = subprocess.run([_tool("nasm"), "-O1", "-f", "bin", src, "-o", out], capture_output=True, text=True)
        if proc.returncode != 0:
            raise X86Error(f"nasm hatası: {proc.stderr.strip()}")
        with open(out, "rb") as fh: data = fh.read()
    if len(data) > MAX_KERNEL:
        raise X86Error(f"Çekirdek çok büyük: {len(data)} bayt (en çok {MAX_KERNEL}).")
    return data


def build_image(module: CANModule, grants, graphics: bool = False, *, kernel: bytes | None = None) -> bytes:
    """A bootable 1.44 MB floppy image: boot sector, then the kernel. `graphics`: the boot sector switches the
    screen to VGA mode 13h (320x200, 256 colours, memory at 0xA0000) with the BIOS before entering protected mode."""
    if kernel is None:
        kernel = build_kernel(module, grants)
    if not 0 < len(kernel) <= MAX_KERNEL:
        raise X86Error("Geçersiz çekirdek boyutu.")
    sectors = -(-len(kernel) // 512)
    with tempfile.TemporaryDirectory() as tmp:
        src, out = os.path.join(tmp, "boot.asm"), os.path.join(tmp, "boot.bin")
        with open(src, "w", encoding="utf-8") as fh: fh.write(BOOT_SECTOR % {"sectors": sectors, "video": "    mov ax, 0x0013\n    int 0x10" if graphics else ""})
        proc = subprocess.run([_tool("nasm"), "-f", "bin", src, "-o", out], capture_output=True, text=True)
        if proc.returncode != 0:
            raise X86Error(f"nasm hatası (önyükleme sektörü): {proc.stderr.strip()}")
        with open(out, "rb") as fh: boot = fh.read()
    if len(boot) != 512:
        raise X86Error(f"Önyükleme sektörü 512 bayt olmalı, {len(boot)} bayt.")
    image = boot + kernel.ljust(sectors * 512, b"\0")
    return image.ljust(FLOPPY_SIZE, b"\0")


# ---- 2.4.0 (decision 0083): boot from a hard disk or USB stick (BIOS/CSM) with a real VBE framebuffer ----
HDD_STAGE2_LBA, HDD_STAGE2_SECTORS = 1, 8
HDD_KERNEL_LBA = 64                       # LBA 64 .. 2047 are free before the first partition (which starts at LBA 4096)
HDD_FB_INFO = 0x500                       # 'CANF', lfb, pitch, width, height, bpp, flags (1 = ROM font copied to 0x30000)
HDD_FONT = 0x30000

HDD_MBR = r"""
bits 16
org 0x7C00
start:
    cli
    xor ax, ax
    mov ds, ax
    mov es, ax
    mov ss, ax
    mov sp, 0x7C00
    sti
    mov [drive], dl
    mov ah, 0x41                 ; BIOS extensions (LBA reads) present?
    mov bx, 0x55AA
    int 0x13
    jc .fail
    cmp bx, 0xAA55
    jne .fail
    mov si, dap
    mov ah, 0x42
    mov dl, [drive]
    int 0x13
    jc .fail
    mov dl, [drive]
    jmp 0x0000:0x7E00
.fail:
    mov si, failed
.print:
    lodsb
    test al, al
    jz .stop
    mov ah, 0x0E
    xor bx, bx
    int 0x10
    jmp .print
.stop:
    hlt
    jmp .stop
dap:
    db 0x10, 0
    dw %(stage2_sectors)d
    dw 0x7E00, 0x0000
    dq %(stage2_lba)d
drive: db 0
failed: db 'CAN: disk read error (LBA)', 13, 10, 0
times 446-($-$$) db 0
"""

HDD_STAGE2 = r"""
bits 16
org 0x7E00
KSECT equ %(sectors)d
KLBA equ %(klba)d
stage2:
    mov [drive2], dl
    ; --- the ROM 8x16 font (the kernel draws text with it when there is no VGA text mode) -> 0x30000 ---
    push es
    mov ax, 0x1130
    mov bh, 6
    int 0x10
    push ds
    mov si, bp
    push es
    pop ds
    mov ax, 0x3000
    mov es, ax
    xor di, di
    mov cx, 2048
    cld
    rep movsw
    pop ds
    pop es
    ; --- VBE: pick a linear-framebuffer mode with 8 or 32 bits per pixel, at least 800x600, the smallest, 8 bpp first ---
    mov dword [0x500], 0
    mov di, 0x9000
    mov dword [di], 0x32454256   ; 'VBE2'
    mov ax, 0x4F00
    int 0x10
    cmp ax, 0x004F
    jne .novbe
    mov si, [0x900E]
    mov ax, [0x9010]
    mov fs, ax
    mov dword [best], 0xFFFFFFFF
.next:
    mov cx, [fs:si]
    add si, 2
    cmp cx, 0xFFFF
    je .chosen
    mov [cand], cx
    push si
    mov ax, 0x4F01
    mov di, 0xA000
    int 0x10
    pop si
    cmp ax, 0x004F
    jne .next
    mov ax, [0xA000]
    and ax, 0x0091               ; supported, graphics, linear framebuffer
    cmp ax, 0x0091
    jne .next
    movzx eax, byte [0xA019]     ; bits per pixel
    cmp al, 8
    je .bpp_ok
    cmp al, 32
    jne .next
.bpp_ok:
    movzx ebx, word [0xA012]
    cmp ebx, %(minw)d
    jb .next
    movzx edx, word [0xA014]
    cmp edx, %(minh)d
    jb .next
    imul ebx, edx
    shl ebx, 1
    cmp al, %(tie)d
    jne .score
    inc ebx                      ; the other depth loses a tie (8 bpp wins by default)
.score:
    cmp ebx, [best]
    jae .next
    mov [best], ebx
    mov ax, [cand]
    mov [mode], ax
    jmp .next
.chosen:
    cmp dword [best], 0xFFFFFFFF
    je .novbe
    mov bx, [mode]
    mov ax, 0x4F01
    mov cx, bx
    mov di, 0xA000
    int 0x10
    mov ax, 0x4F02
    mov bx, [mode]
    or bx, 0x4000
    int 0x10
    cmp ax, 0x004F
    jne .novbe
    mov eax, [0xA028]
    mov [0x504], eax
    movzx eax, word [0xA010]
    mov [0x508], eax
    movzx eax, word [0xA012]
    mov [0x50C], eax
    movzx eax, word [0xA014]
    mov [0x510], eax
    movzx eax, byte [0xA019]
    mov [0x514], eax
    mov dword [0x518], 1
    mov dword [0x500], 0x464E4143   ; 'CANF'
.novbe:
    ; --- the kernel: LBA KLBA.. in chunks of 32 sectors through 0x10000, copied to 0x100000 with int 15h/87h ---
    mov word [left], KSECT
    mov dword [lba], KLBA
.chunk:
    mov ax, [left]
    cmp ax, 32
    jbe .count
    mov ax, 32
.count:
    mov [dap2 + 2], ax
    mov eax, [lba]
    mov [dap2 + 8], eax
    mov dword [dap2 + 12], 0
    mov bp, 4
.try:
    mov si, dap2
    mov ah, 0x42
    mov dl, [drive2]
    int 0x13
    jnc .read
    xor ax, ax
    mov dl, [drive2]
    int 0x13
    dec bp
    jnz .try
    mov si, failed
    jmp .print
.read:
    mov eax, [dest]
    mov [tbl + 26], ax
    shr eax, 16
    mov [tbl + 28], al
    mov cx, [dap2 + 2]
    shl cx, 8                    ; words
    mov ah, 0x87
    mov si, tbl
    int 0x15
    jc .fail2
    movzx eax, word [dap2 + 2]
    mov ebx, eax
    shl ebx, 9
    add [dest], ebx
    add [lba], eax
    sub [left], ax
    jnz .chunk
    cli
    in al, 0x92
    or al, 2
    and al, 0xFE
    out 0x92, al
    lgdt [gdt_pointer]
    mov eax, cr0
    or eax, 1
    mov cr0, eax
    jmp 0x08:protected
.fail2:
    mov si, failed
.print:
    lodsb
    test al, al
    jz .stop
    mov ah, 0x0E
    xor bx, bx
    int 0x10
    jmp .print
.stop:
    hlt
    jmp .stop
bits 32
protected:
    mov ax, 0x10
    mov ds, ax
    mov es, ax
    mov fs, ax
    mov gs, ax
    mov ss, ax
    mov esp, 0x90000
    cld                          ; real RAM is not zeroed by every firmware: clear the kernel's state areas
    xor eax, eax
    mov edi, 0x600
    mov ecx, (0x2000 - 0x600) / 4
    rep stosd
    mov edi, 0x980000
    mov ecx, 0x80000 / 4
    rep stosd
    mov edi, 0x1980000
    mov ecx, 0x1000 / 4
    rep stosd
    mov edi, 0x100000 + KSECT * 512
    mov ecx, 0x1000 / 4
    rep stosd
    jmp 0x100000
bits 16
drive2: db 0
mode: dw 0
cand: dw 0
best: dd 0
left: dw 0
lba: dd 0
dest: dd 0x100000
dap2:
    db 0x10, 0
    dw 0
    dw 0x0000, 0x1000
    dq 0
tbl:
    times 16 db 0
    dw 0xFFFF, 0x0000
    db 0x01, 0x93, 0, 0
    dw 0xFFFF, 0x0000
    db 0x10, 0x93, 0, 0
    times 16 db 0
failed: db 'CAN: kernel read error', 13, 10, 0
align 8
gdt:
    dq 0
    dq 0x00CF9A000000FFFF
    dq 0x00CF92000000FFFF
gdt_pointer:
    dw gdt_pointer - gdt - 1
    dd gdt
times %(stage2_bytes)d-($-$$) db 0
"""


def _nasm_bin(source: str, what: str) -> bytes:
    with tempfile.TemporaryDirectory() as tmp:
        src, out = os.path.join(tmp, "x.asm"), os.path.join(tmp, "x.bin")
        with open(src, "w", encoding="utf-8") as fh: fh.write(source)
        proc = subprocess.run([_tool("nasm"), "-f", "bin", src, "-o", out], capture_output=True, text=True)
        if proc.returncode != 0:
            raise X86Error(f"nasm hatası ({what}): {proc.stderr.strip()}")
        with open(out, "rb") as fh: return fh.read()


def build_hdd_image(module: CANModule, grants, kernel: bytes | None = None, partitions: bytes = b"", min_size=(800, 600), prefer32: bool = False, fixed_sectors: int = 0) -> bytes:
    """A raw disk image for USB sticks and hard disks (BIOS / CSM boot): LBA 0 MBR, LBA 1-8 second stage (VBE mode
    and framebuffer hand-over, kernel copy), LBA 64 on the kernel. `partitions` (the 4 x 16 byte table) is placed
    in the MBR; the default is one active placeholder partition so that strict BIOSes accept the stick."""
    if kernel is None:
        kernel = build_kernel(module, grants)
    sectors = fixed_sectors or -(-len(kernel) // 512)      # fixed_sectors (2.18.0): the installer's boot sectors always load the whole 1 MB kernel area
    mbr = _nasm_bin(HDD_MBR % {"stage2_sectors": HDD_STAGE2_SECTORS, "stage2_lba": HDD_STAGE2_LBA}, "MBR")
    stage2 = _nasm_bin(HDD_STAGE2 % {"sectors": sectors, "klba": HDD_KERNEL_LBA, "minw": min_size[0], "minh": min_size[1], "tie": 8 if prefer32 else 32, "stage2_bytes": HDD_STAGE2_SECTORS * 512}, "stage 2")
    if len(mbr) != 446:
        raise X86Error(f"MBR-kodu 446 bayt olmalı, {len(mbr)} bayt.")
    if len(stage2) != HDD_STAGE2_SECTORS * 512:
        raise X86Error(f"İkinci aşama {HDD_STAGE2_SECTORS * 512} bayt olmalı, {len(stage2)} bayt.")
    if not partitions:
        total = HDD_KERNEL_LBA + sectors
        partitions = bytes([0x80, 0, 2, 0, 0xDA, 0xFE, 0xFF, 0xFF]) + (1).to_bytes(4, "little") + (total - 1).to_bytes(4, "little") + b"\0" * 48
    image = mbr + partitions.ljust(64, b"\0") + b"\x55\xAA" + stage2
    image = image.ljust(HDD_KERNEL_LBA * 512, b"\0") + kernel.ljust(sectors * 512, b"\0")
    return image.ljust(-(-len(image) // 512) * 512, b"\0")
