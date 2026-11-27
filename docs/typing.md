# CAN typing modes

CAN has three ways to give a value a type. They work together.

## 1. Declared types
Write the type where the name is introduced:

    let sayi: tam = 3
    fn topla(a: tam, b: tam): tam
        return a + b
    end

Names: `tam`/`int`, `ondalık`/`float`, `mantıksal`/`bool`, `metin`/`text`, `liste[T]`/`list[T]` (T is a scalar type). Declared types are checked by the interpreter at run time and by the checker and lowering before the program runs.

## 2. Inferred types
A function parameter or return type that is not written is taken from the call sites and the returned values. If the call sites disagree, that is a type error. A function that is never called has no inferred type. Inference only reads the program.

## 3. Dynamic values
A `let` without a declared type can be given a different type later. The interpreter allows this. The lowered subset does not, so such a program runs on the interpreter (`auto` falls back). See `examples/acceptance/geri_donus_yorumlayici.can`.

## Which engine runs a program
`can <file>` (engine `auto`) lowers the program to CAN IR and runs it on the VM when it is inside the lowered subset. Otherwise it runs on the interpreter. The two engines agree on every program both can run; `tests/test_parity.py` and the acceptance tests check this.

Syntax errors and type errors found by the checker are reported with a line and a column, whichever engine runs the program.

## Operators and built-ins
There is no implicit conversion between `tam` and `ondalık`. Use `ondalık_sayı`/`tam_sayı`. The operator and built-in function rules live in one table (`can/rules.py`); the checker and lowering both use it.
