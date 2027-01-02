# 0021 — Fixed-width integers and bytes

Status: accepted (0.79.0)

## Why
Operating-system and file-format code works with exact widths: a byte, a 16-bit port, a 32-bit address. `tam` is always 64-bit signed, so it cannot say "this is a byte" and cannot catch a value that no longer fits one.

## What
- Six new integer types: `u8`, `u16`, `u32` (unsigned) and `i8`, `i16`, `i32` (signed). `tam` stays the 64-bit signed integer.
- A byte array is `liste[u8]`. There is no separate bytes type.
- No implicit conversion, in either direction. `u8(x)` converts a `tam` or another width to `u8`; `tam_sayı(x)` widens to `tam`. A value that does not fit stops the program ("Tam sayı taşması (u8).").
- Arithmetic (`+ - *`) and `%` need both sides of the same width. A result that does not fit stops the program, as for `tam`. `/` is not available (as for `tam`, it is for `ondalık` only). Unary minus works on signed widths only.
- Comparisons need the same width on both sides. `u8` and `tam` never mix.
- Bit functions, with Turkish and English names: `bit_ve`/`bit_and`, `bit_veya`/`bit_or`, `bit_özel`/`bit_xor`, `bit_değil`/`bit_not`, `sola_kaydır`/`shift_left`, `sağa_kaydır`/`shift_right`. They work on every integer width, `tam` included. Both values have the same width; the shift amount is a `tam` from 0 to width-1, otherwise the program stops. Shifting left drops the bits shifted out: it is the one operation that does not trap. Shifting right is arithmetic for signed and logical for unsigned values.
- `tür(x)` gives `u8`, `i32` and so on. Records may have fixed-width fields. Results may hold them (`sonuç[u8]`).

The example computes with bytes:

    değişken a: u8 = u8(200)
    değişken b: u8 = u8(50)
    yazdır(a + b)
    yazdır(tür(a))
    yazdır(bit_ve(a, u8(15)))
    yazdır(sağa_kaydır(a, 3))
    yazdır(tam_sayı(a) * 1000)
    değişken bayt: liste[u8] = [u8(72), u8(105)]
    yazdır(bayt)

## How
- CAN IR: an `int` type already carries bits and signedness. New operations: `int_cast [TypeOperand(T), v]` (checked conversion between integer types) and `bit_and`, `bit_or`, `bit_xor`, `bit_not`, `bit_shl`, `bit_shr` (first operand is the integer type). Lowering follows every `add`, `sub`, `mul` on a fixed width with an `int_cast` to the same type, which is the range check.
- Bytecode: `ICAST`, `BIT`. The bytecode verifier checks the type and the operation name.
- The interpreter has no static types, so a fixed-width value is an `int` subclass that carries its width. `tam` and a fixed width never pass for each other in declared types.
- One range check (`int_cast`) and one bit routine (`bit_op`) are shared by all engines.

## Not decided here
- `u64` (it does not fit the 64-bit signed `tam`), wrapping arithmetic, a byte string literal, operators (`&`, `|`, `<<`) instead of functions, a width-aware integer division.
