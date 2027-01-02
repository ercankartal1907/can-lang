"""Decimal numbers of the x86 back end (2.18.18, decision 0144): a double in the 8-byte slot, high half in edx, low half in eax.

SSE2 does the four operations and `ondalık_sayı(tam)`. Comparison and `tam_sayı(ondalık)` work on the bits. Text in both
directions is exact, with whole numbers of BIG dwords: the shortest digits that read back as the same number (Python's
`repr`), and the nearest double to what a text says. Added to a program only when it uses a decimal number."""
from __future__ import annotations

from ..ir.eval import MAX_CONVERT_TEXT

INFINITE = "Sonlu olmayan ondalık sonuç."
FLOAT_BAD = "Ondalık sayıya dönüştürülemedi."
BIG = 52                    # 1664 bits: 10 to the power 458 and 2 to the power 1077 fit, with room for one more digit

# On a bare machine an interrupt may use the same registers, so nothing stays in them while interrupts are open.
_SHUT, _OPEN = "    pushfd\n    cli", "    popfd"


def _operation(name, instruction, check=""):
    return f"""
__f{name}:                          ; a = edx:eax, b = ecx:ebx -> edx:eax
{check}    push edx
    push eax
    push ecx
    push ebx
@SHUT@
    movsd xmm0, [esp+@AT@+8]
    {instruction} xmm0, [esp+@AT@]
    movsd [esp+@AT@+8], xmm0
@OPEN@
    add esp, 8
    pop eax
    pop edx
    jmp __ffinite
"""


OPERATIONS = _operation("add", "addsd") + _operation("sub", "subsd") + _operation("mul", "mulsd") + _operation("div", "divsd", """    lea esi, [ecx+ecx]
    or esi, ebx
    jnz .divide
    mov eax, @ZERO_DIV@
    jmp __trap
.divide:
""") + """
__ffinite:                       ; edx:eax = a result: stops the program when it is not a number any more
    mov ecx, edx
    and ecx, 0x7FF00000
    cmp ecx, 0x7FF00000
    je .infinite
    ret
.infinite:
    mov eax, @INFINITE@
    jmp __trap

__fkey:                          ; edx:eax = decimal -> a whole number in the same order (-0.0 and 0.0 are equal)
    test edx, edx
    jns .done
    and edx, 0x7FFFFFFF
    neg edx
    neg eax
    sbb edx, 0
.done:
    ret

__int_float:                     ; edx:eax = whole number -> the nearest decimal: both halves are exact, their sum rounds once
    push edx
    push eax
    xor dword [esp], 0x80000000
@SHUT@
    cvtsi2sd xmm0, dword [esp+@AT@]
    addsd xmm0, [float_31]
    cvtsi2sd xmm1, dword [esp+@AT@+4]
    mulsd xmm1, [float_32]
    addsd xmm0, xmm1
    movsd [esp+@AT@], xmm0
@OPEN@
    pop eax
    pop edx
    ret

__float_int:                     ; edx:eax = decimal -> whole number, towards zero
    mov ebx, edx
    mov ecx, edx
    shr ecx, 20
    and ecx, 0x7FF
    sub ecx, 1023
    js .zero
    cmp ecx, 63
    jae .edge
    and edx, 0xFFFFF
    or edx, 0x100000
    sub ecx, 52
    jbe .right
    shld edx, eax, cl
    shl eax, cl
    jmp .signed
.right:
    neg ecx
    cmp ecx, 32
    jb .near
    mov eax, edx
    xor edx, edx
    shr eax, cl
    jmp .signed
.near:
    shrd eax, edx, cl
    shr edx, cl
.signed:
    test ebx, ebx
    jns .done
    neg edx
    neg eax
    sbb edx, 0
.done:
    ret
.zero:
    xor eax, eax
    xor edx, edx
    ret
.edge:                           ; only -2^63 still fits
    cmp edx, 0xC3E00000
    jne .over
    mov edx, 0x80000000
    test eax, eax
    jz .done
.over:
    mov eax, @NUMBER_RANGE@
    jmp __trap
"""

NUMBERS = """
__big_set:                       ; edi = place: becomes edx:eax (keeps edi)
    push edi
    push eax
    xor eax, eax
    mov ecx, @BIG@
    rep stosd
    pop eax
    pop edi
    mov [edi], eax
    mov [edi+4], edx
    ret

__big_mul:                       ; edi = number: times ebx, plus edx (keeps edi, esi, ebx)
    push esi
    push edi
    mov esi, edx
    mov ecx, @BIG@
.next:
    mov eax, [edi]
    mul ebx
    add eax, esi
    adc edx, 0
    mov [edi], eax
    mov esi, edx
    add edi, 4
    dec ecx
    jnz .next
    pop edi
    pop esi
    ret

__big_ten:                       ; edi = number: times 10
    mov ebx, 10
    xor edx, edx
    jmp __big_mul

__big_shl:                       ; edi = number: times 2^ecx
    test ecx, ecx
    jz .done
    mov eax, ecx
    cmp eax, 31
    jbe .part
    mov eax, 31
.part:
    sub ecx, eax
    push ecx
    mov ecx, eax
    mov ebx, 1
    shl ebx, cl
    xor edx, edx
    call __big_mul
    pop ecx
    jmp __big_shl
.done:
    ret

__big_cmp:                       ; flags of [esi] against [edi] (keeps esi, edi, ebx)
    mov ecx, @BIG@
.next:
    mov eax, [esi+ecx*4-4]
    cmp eax, [edi+ecx*4-4]
    jne .done
    dec ecx
    jnz .next
.done:
    ret

__big_sub:                       ; [edi] = [edi] - [esi] (keeps esi, edi, ebx)
    mov ecx, @BIG@
    xor edx, edx
.next:
    mov eax, [esi+edx*4]
    sbb [edi+edx*4], eax
    inc edx
    dec ecx
    jnz .next
    ret

__big_add:                       ; [edi] = [edi] + [esi] (keeps esi, edi, ebx)
    mov ecx, @BIG@
    xor edx, edx
.next:
    mov eax, [esi+edx*4]
    adc [edi+edx*4], eax
    inc edx
    dec ecx
    jnz .next
    ret
"""

# The free-format algorithm of Steele and White: R / S is what is left, M the distance to the number below, M (or 2 M just
# above a power of two) to the number above. A digit is the last one when what is left cannot be told from a neighbour.
TO_TEXT = """
__float_text:                    ; edx:eax = decimal -> esi = its text (ASCII), ecx = length
    push ebp
    mov edi, float_out
    test edx, edx
    jns .positive
    mov byte [edi], '-'
    inc edi
    and edx, 0x7FFFFFFF
.positive:
    mov [float_at], edi
    mov ecx, edx
    or ecx, eax
    jnz .number
    mov dword [edi], 0x302E30
    add edi, 3
    jmp .finish
.number:
    mov ecx, edx
    shr ecx, 20
    and edx, 0xFFFFF
    xor ebp, ebp                 ; 1: a power of two, the number below is nearer
    test ecx, ecx
    jz .small
    cmp ecx, 1
    je .full
    mov ebx, edx
    or ebx, eax
    jnz .full
    inc ebp
.full:
    or edx, 0x100000
    jmp .made
.small:
    inc ecx
.made:
    sub ecx, 1075                ; edx:eax * 2^ecx
    push ecx
    mov ebx, eax
    and ebx, 1
    mov [float_odd], ebx
    mov edi, big_r
    call __big_set
    mov eax, 1
    xor edx, edx
    mov edi, big_s
    call __big_set
    mov eax, 1
    mov edi, big_m
    call __big_set
    mov ecx, [esp]
    test ecx, ecx
    js .fraction
    call __big_shl
    mov ecx, [esp]
    lea ecx, [ecx+ebp+1]
    mov edi, big_r
    call __big_shl
    lea ecx, [ebp+1]
    jmp .shifted
.fraction:
    lea ecx, [ebp+1]
    mov edi, big_r
    call __big_shl
    mov ecx, [esp]
    neg ecx
    lea ecx, [ecx+ebp+1]
.shifted:
    mov edi, big_s
    call __big_shl
    mov dword [esp], 0           ; [esp] = where the point goes
.up:
    call .high
    jz .down
    mov edi, big_s
    call __big_ten
    inc dword [esp]
    jmp .up
.down:
    call .tenfold
    call .high
    jnz .digits
    dec dword [esp]
    jmp .down
.digits:
    push 0                       ; [esp] = how many digits
.digit:
    xor ebx, ebx
    mov esi, big_s
    mov edi, big_r
.count:
    push edi
    xchg esi, edi
    call __big_cmp
    pop edi
    mov esi, big_s
    jb .counted
    call __big_sub
    inc ebx
    jmp .count
.counted:
    push ebx
    mov esi, big_r
    mov edi, big_m
    call __big_cmp               ; low: this digit is near enough
    mov eax, 0
    setb al
    jne .low_known
    mov eax, 1
    sub eax, [float_odd]
.low_known:
    push eax
    call .high
    pop ecx
    pop ebx
    test eax, eax
    jnz .is_high
    test ecx, ecx
    jnz .last
    call .put
    call .tenfold
    jmp .digit
.is_high:
    test ecx, ecx
    jz .next_up
    push ebx                     ; both are near enough: the nearer one, the even one in the middle
    mov esi, big_r
    mov edi, big_t
    mov ecx, @BIG@
    rep movsd
    mov esi, big_r
    mov edi, big_t
    call __big_add
    mov esi, big_t
    mov edi, big_s
    call __big_cmp
    pop ebx
    jb .last
    ja .next_up
    test ebx, 1
    jz .last
.next_up:
    inc ebx
.last:
    call .put
    pop edx                      ; digits
    pop ebx                      ; point
    mov edi, [float_at]
    mov esi, float_digits
    cmp ebx, 16
    jg .exponent
    cmp ebx, -4
    jle .exponent
    test ebx, ebx
    jg .whole
    mov word [edi], 0x2E30       ; 0.000ddd
    add edi, 2
    mov ecx, ebx
    neg ecx
    mov al, '0'
    rep stosb
    mov ecx, edx
    rep movsb
    jmp .finish
.whole:
    mov ecx, ebx
    cmp ecx, edx
    jae .zeros
    rep movsb                    ; dd.ddd
    mov byte [edi], '.'
    inc edi
    mov ecx, edx
    sub ecx, ebx
    rep movsb
    jmp .finish
.zeros:
    mov ecx, edx                 ; ddd000.0
    rep movsb
    mov ecx, ebx
    sub ecx, edx
    mov al, '0'
    rep stosb
    mov word [edi], 0x302E
    add edi, 2
    jmp .finish
.exponent:
    movsb
    mov ecx, edx
    dec ecx
    jz .no_point
    mov byte [edi], '.'
    inc edi
    rep movsb
.no_point:
    mov byte [edi], 'e'
    mov byte [edi+1], '+'
    dec ebx
    jns .signed
    mov byte [edi+1], '-'
    neg ebx
.signed:
    add edi, 2
    mov eax, ebx
    cmp eax, 100
    jb .two
    mov byte [edi], '1'
    sub eax, 100
    cmp eax, 100
    jb .hundreds
    mov byte [edi], '2'
    sub eax, 100
    cmp eax, 100
    jb .hundreds
    mov byte [edi], '3'
    sub eax, 100
.hundreds:
    inc edi
.two:
    mov bl, 10
    div bl
    add ax, 0x3030
    mov [edi], ax
    add edi, 2
.finish:
    mov esi, float_out
    mov ecx, edi
    sub ecx, esi
    pop ebp
    ret
.put:                            ; ebx = digit
    mov eax, [esp+4]
    inc dword [esp+4]
    add ebx, '0'
    mov [float_digits+eax], bl
    ret
.tenfold:
    mov edi, big_r
    call __big_ten
    mov edi, big_m
    jmp __big_ten
.high:                           ; eax = 1 (and not ZF): what is left reaches the number above
    mov esi, big_r
    mov edi, big_t
    mov ecx, @BIG@
    rep movsd
    mov esi, big_m
    mov edi, big_t
    call __big_add
    test ebp, ebp
    jz .added
    call __big_add
.added:
    mov esi, big_t
    mov edi, big_s
    call __big_cmp
    mov eax, 0
    seta al
    jne .high_known
    mov eax, 1
    sub eax, [float_odd]
.high_known:
    test eax, eax
    ret
"""

FROM_TEXT = """
__parse_float:                   ; esi = text -> edx:eax = the decimal in it and ecx = 1; ecx = 0 and eax = why not
    cmp dword [esi+4], @MAX_CONVERT_TEXT@
    jbe .fits
    mov eax, @NUMBER_LONG@
    xor ecx, ecx
    ret
.fits:
    push ebp
    mov eax, [esi]
    add esi, 8
    add eax, esi
    push eax
    mov edi, float_in            ; first in plain letters: digits of every script, one kind of space, no capitals
.plain:
    cmp esi, [esp]
    je .plained
    call __decode
    add esi, ecx
    mov ebx, number_ranges
.range:
    cmp eax, [ebx+4]
    jbe .candidate
    add ebx, 12
    jmp .range
.candidate:
    mov ecx, eax
    sub ecx, [ebx]
    jb .letter
    mov al, ' '
    cmp dword [ebx+8], 0
    jne .write
    mov eax, ecx
    add al, '0'
    jmp .write
.letter:
    cmp eax, 127
    ja .unreadable
    cmp eax, 'A'
    jb .write
    cmp eax, 'Z'
    ja .write
    add al, 32
.write:
    mov [edi], al
    inc edi
    jmp .plain
.unreadable:
    pop eax
    jmp .bad
.plained:
    pop eax
    mov esi, float_in
.trim_start:
    cmp esi, edi
    je .bad
    cmp byte [esi], ' '
    jne .trim_end
    inc esi
    jmp .trim_start
.trim_end:
    cmp byte [edi-1], ' '
    jne .trimmed
    dec edi
    jmp .trim_end
.trimmed:
    mov byte [edi], 0            ; a mark no part of a number matches
    mov [float_at], edi
    mov dword [float_sign], 0
    mov al, [esi]
    cmp al, '+'
    je .signed
    cmp al, '-'
    jne .unsigned
    mov dword [float_sign], 0x80000000
.signed:
    inc esi
.unsigned:
    mov ecx, [float_at]
    sub ecx, esi
    mov edx, float_names
.name:                           ; inf, nan and infinity are numbers to Python, but not finite ones
    movzx eax, byte [edx]
    inc edx
    test eax, eax
    jz .digits
    cmp eax, ecx
    jne .other_name
    push esi
    push ecx
    mov edi, edx
    repe cmpsb
    pop ecx
    pop esi
    je .infinite
.other_name:
    add edx, eax
    jmp .name
.digits:
    push esi
    xor eax, eax
    xor edx, edx
    mov edi, big_r
    call __big_set
    pop esi
    xor ebp, ebp                 ; the power of ten
    mov dword [float_seen], 0    ; 1: a digit, 2: the point
    mov dword [float_count], 0   ; digits from the first that is not zero
.next:
    movzx eax, byte [esi]
    inc esi
    cmp al, '_'
    je .underscore
    cmp al, '.'
    je .point
    cmp al, 'e'
    je .power
    sub al, '0'
    cmp al, 9
    ja .ended
    or dword [float_seen], 1
    test dword [float_seen], 2
    jz .take
    dec ebp
.take:
    mov edx, eax
    or eax, [float_count]
    jz .next                     ; zeros in front
    inc dword [float_count]
    mov ebx, 10
    call __big_mul
    jmp .next
.point:
    test dword [float_seen], 2
    jnz .bad
    or dword [float_seen], 2
    jmp .next
.underscore:
    call .between
    jc .bad
    jmp .next
.between:                        ; esi = after an underscore: CF when it is not between two digits
    movzx eax, byte [esi-2]
    call .is_digit
    jc .no
    movzx eax, byte [esi]
.is_digit:
    sub al, '0'
    cmp al, 10
    cmc
.no:
    ret
.power:
    test dword [float_seen], 1
    jz .bad
    xor ebx, ebx                 ; the exponent, held at 100000
    xor edx, edx                 ; 1: negative, 2: a digit was there
    movzx eax, byte [esi]
    cmp al, '+'
    je .power_sign
    cmp al, '-'
    jne .power_next
    or edx, 1
.power_sign:
    inc esi
.power_next:
    movzx eax, byte [esi]
    inc esi
    cmp al, '_'
    je .power_underscore
    sub al, '0'
    cmp al, 9
    ja .power_ended
    or edx, 2
    cmp ebx, 100000
    jae .power_next
    lea ebx, [ebx+ebx*4]
    lea ebx, [eax+ebx*2]
    jmp .power_next
.power_underscore:
    call .between
    jc .bad
    jmp .power_next
.power_ended:
    test edx, 2
    jz .bad
    test edx, 1
    jz .power_add
    neg ebx
.power_add:
    add ebp, ebx
.ended:
    dec esi
    cmp esi, [float_at]
    jne .bad
    test dword [float_seen], 1
    jz .bad
    mov ecx, [float_count]
    test ecx, ecx
    jz .zero
    add ecx, ebp
    cmp ecx, 310
    jg .infinite
    cmp ecx, -330
    jl .zero
    mov eax, 1                   ; R / S = the number
    xor edx, edx
    mov edi, big_s
    call __big_set
    test ebp, ebp
    js .divide
    mov edi, big_r
.tens:
    test ebp, ebp
    jz .scaled
    call __big_ten
    dec ebp
    jmp .tens
.divide:
    call __big_ten
    inc ebp
    jnz .divide
.scaled:
    mov edi, big_s
    call .bits
    push eax
    mov edi, big_r
    call .bits
    pop ecx
    sub eax, ecx                 ; now make 1 <= R / S < 2, times 2^ebp
    mov ebp, eax
    mov ecx, eax
    test ecx, ecx
    jns .wide
    neg ecx
    jmp .align
.wide:
    mov edi, big_s
.align:
    call __big_shl
    mov esi, big_r
    mov edi, big_s
    call __big_cmp
    jae .aligned
    mov edi, big_r
    mov ecx, 1
    call __big_shl
    dec ebp
.aligned:
    cmp ebp, 1023
    jg .infinite
    mov ecx, 53                  ; bits that fit; fewer below the smallest normal number
    lea eax, [ebp+1075]
    cmp eax, 53
    jge .bits_known
    mov ecx, eax
    test ecx, ecx
    js .zero
.bits_known:
    push 0
    push 0                       ; the bits so far
    test ecx, ecx
    jz .round
.bit:
    push ecx
    shl dword [esp+4], 1
    rcl dword [esp+8], 1
    mov esi, big_r
    mov edi, big_s
    call __big_cmp
    jb .clear
    inc dword [esp+4]
    mov esi, big_s
    mov edi, big_r
    call __big_sub
.clear:
    mov edi, big_r
    mov ecx, 1
    call __big_shl
    pop ecx
    dec ecx
    jnz .bit
.round:
    mov esi, big_r
    mov edi, big_s
    call __big_cmp
    pop eax
    pop edx
    jb .rounded
    ja .more
    test eax, 1
    jz .rounded
.more:
    add eax, 1
    adc edx, 0
.rounded:
    lea ecx, [ebp+1022]
    cmp ecx, 0
    jle .packed
    shl ecx, 20
    add edx, ecx
    cmp edx, 0x7FF00000
    jae .infinite
.packed:
    or edx, [float_sign]
    mov ecx, 1
    pop ebp
    ret
.zero:
    xor eax, eax
    xor edx, edx
    jmp .packed
.infinite:
    mov eax, @INFINITE@
    jmp .failed
.bad:
    mov eax, @FLOAT_BAD@
.failed:
    xor ecx, ecx
    xor edx, edx
    pop ebp
    ret
.bits:                           ; edi = number, not zero -> eax = its length in bits
    mov ecx, @BIG@
.top:
    dec ecx
    mov eax, [edi+ecx*4]
    test eax, eax
    jz .top
    bsr eax, eax
    shl ecx, 5
    lea eax, [eax+ecx+1]
    ret
"""

SHOW_FLOAT = """
__show_float:                    ; esi = slot
    mov eax, [esi]
    mov edx, [esi+4]
    call __float_text
    mov edx, ecx
    jmp __put
"""

DATA = ["align 8, db 0", "float_31: dd 0, 0x41E00000", "float_32: dd 0, 0x41F00000",
        "float_at: dd 0", "float_odd: dd 0", "float_sign: dd 0", "float_seen: dd 0", "float_count: dd 0",
        "float_out: times 8 dd 0", "float_digits: times 5 dd 0", f"float_in: times {MAX_CONVERT_TEXT // 4 + 1} dd 0",
        "float_names: db 3, 'inf', 3, 'nan', 8, 'infinity', 0", "align 4, db 0",
        *(f"big_{name}: times {BIG} dd 0" for name in "rsmt")]

START = """    mov eax, cr0
    and eax, ~12
    or eax, 2
    mov cr0, eax
    mov eax, cr4
    or eax, 0x600
    mov cr4, eax
    push 0x1F80
    ldmxcsr [esp]
    pop eax""".split("\n")


def runtime(strings, bare, shown, messages):
    """(text, data lines). `bare`: the program runs without an operating system; `shown`: decimals inside other values are written."""
    text = OPERATIONS + NUMBERS + TO_TEXT + FROM_TEXT + (SHOW_FLOAT if shown else "")
    text = text.replace("@SHUT@\n", _SHUT + "\n" if bare else "").replace("@OPEN@\n", _OPEN + "\n" if bare else "")
    text = text.replace("@AT@", "4" if bare else "0").replace("@BIG@", str(BIG)).replace("@MAX_CONVERT_TEXT@", str(MAX_CONVERT_TEXT))
    for name, message in {"INFINITE": INFINITE, "FLOAT_BAD": FLOAT_BAD, **messages}.items():
        text = text.replace(f"@{name}@", strings.label(message))
    return text, DATA
