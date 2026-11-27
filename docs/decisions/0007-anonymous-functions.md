# 0007: anonymous functions

Status: accepted (0.45.0).

## Decision
A function can be written where a value is expected, without a name:

    let iki_kat = fn(x: tam): tam
        return x * 2
    end
    yazdır(iki_kat(21))

It is a closure (decision 0006): it captures the values visible where it is written, by copy, and it cannot write a captured variable. It has the same type rules as a named nested function: every parameter and the result must be declared, so that its type `işlev(...)` is known. Passing one to a function that expects `işlev(tam): tam` works like any other function value.

## Why this design
- The parser reads `fn` followed by `(` in an expression as an anonymous function. A named function still starts with `fn name(`, so the two do not clash.
- It reuses the nested-function machinery: the body is a nested function with a generated name, lifted and closed in the same way. No new IR instruction is needed.

## Calling it in place (decided in 0.46.0)
An anonymous function can be called where it is written, in parentheses: `(fn(x: tam): tam ... end)(3)`. The arguments are checked like any other call. A call on an arbitrary expression, such as the result of a call, is not part of this step.

## Not decided here
- Recursion: an anonymous function cannot call itself, as in 0006.
