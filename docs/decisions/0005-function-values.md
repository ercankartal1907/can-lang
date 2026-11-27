# 0005: functions as values

Status: accepted (0.40.0); implemented in 0.41.0.

## Decision
A top-level function can be passed as an argument, stored in a `let`, and called through that name. Closures are not part of this step: a function value does not capture local variables, and only top-level functions can be values.

## Syntax
A function type is written with the keyword `işlev` (English: `function`): `işlev(T1, T2): R` lists the parameter types and the result type. A function value is written as its name only; there is no lambda syntax.

    fn uygula(f: işlev(tam): tam, x: tam): tam
        return f(x)
    end
    fn kare(x: tam): tam
        return x * x
    end
    yazdır(uygula(kare, 4))

This example runs (0.41.0) and prints `16`.

## Why this scope
- Without closures, a function value is only a name for a top-level function. The interpreter can store that name, and the IR can hold it as a value of a function type. No environment has to be copied.
- The existing `FUNCTION` type kind in CAN IR already exists, unused. The signature needs the parameter and result types, so `CANType` gets a signature field in 0.41.0.

## Rules
- A value of a function type can be called with the same argument rules as a named function.
- Calling a value with the wrong number or types of arguments is an error at the call site when the type is known, and at run time otherwise.
- Function values are not compared with `==`. Two function values are equal only if they are the same name.
- Inference (0.16) does not infer function types from call sites in this step. A parameter of function type must be declared.

## Not decided here
- Closures, anonymous functions, and functions defined inside other functions.
- Storing function values in lists (`liste[işlev(...)]`).
