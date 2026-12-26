; CAN OS UEFI loader, last step (2.5.0, decision 0084): runs at 0x7000 in 64-bit mode (identity mapped by the firmware)
; after ExitBootServices, drops to 32-bit protected mode with paging off and jumps to the kernel at 0x100000.
bits 64
org 0x7000
start64:
    cli
    lgdt [rel gdtr]
    lea rax, [rel pm32]
    push qword 0x08
    push rax
    retfq                        ; far return into the 32-bit code segment (compatibility mode)
bits 32
pm32:
    mov eax, 0x10
    mov ds, ax
    mov es, ax
    mov fs, ax
    mov gs, ax
    mov ss, ax
    mov eax, cr0
    and eax, 0x7FFFFFFF          ; paging off (we run from identity-mapped low memory)
    mov cr0, eax
    mov ecx, 0xC0000080          ; EFER
    rdmsr
    and eax, 0xFFFFFEFF          ; long mode off
    wrmsr
    xor eax, eax
    mov cr4, eax
    mov esp, 0x90000
    cld
    ; Firmware page tables can now be reclaimed. Leave ACPI NVS alone.
    xor eax, eax
    mov edi, 0x980000
    mov ecx, 0x80000 / 4
    rep stosd
    mov edi, 0x1980000
    mov ecx, 0x1000 / 4
    rep stosd
    jmp 0x100000
align 8
gdt:
    dq 0
    dq 0x00CF9A000000FFFF
    dq 0x00CF92000000FFFF
gdtr:
    dw 23
    dq gdt
