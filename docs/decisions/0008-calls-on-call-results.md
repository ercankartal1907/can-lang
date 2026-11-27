# 0008: calling the result of a call

Status: accepted (0.47.0).

## Decision
A call can be followed by another call when the first call returns a function value: `ver()(3)`. A call on a call on a call works the same way: `ver()(3)(4)`. The rules are the rules of 0005 and 0007: the value must be a function type, and the arguments are checked against its signature.

## Why this design
- The result of a call that returns a function is already a value (0005). Calling it needs only a postfix call in the grammar, not a new kind of value.
- Both engines and the IR already call any function-typed expression (0007 added the in-place call). This step only lets the parser reach that case after a named call.

## Known limit
A new line that starts with `(` after a call is read as a call on that call. Put a `;`-free statement on a new line that does not start with `(`, or wrap the earlier call in a `let`. The grammar has no statement terminator.
