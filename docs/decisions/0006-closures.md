# 0006: closures

Status: accepted, narrow case. Interpreter (0.43.0); IR, VM and bytecode (0.44.0).

## Context
0005 lets a top-level function be a value. A function that uses a variable from the place where it is written, and that is itself passed or returned, needs that variable. Without closures, a function value can only be a top-level function.

## Proposal
A function written inside another function, or written as a value (`fn(x: tam): tam ... end` without a name), captures the variables it uses when the value is created.

- **Capture by value at creation.** The captured variable keeps the value it had when the function value was created. Later changes to the variable do not affect the function, and changes made by the function to a captured variable are not visible outside (the function receives its own copy). This follows the rest of CAN, where lists are values (0.10).
- **Only what is used.** The closure captures the names its body uses, not every name in scope.
- **Only typed closures.** A closure has a declared signature, like a top-level function value (0005).
- **Interpreter and IR agree.** The interpreter copies the captured values into the function value; the IR gets the captured values as extra operands of a `make_closure` instruction, and `call_value` passes them on. The VM and bytecode carry them the same way.

## Why capture by value
It needs no shared mutable cell, so the IR stays in SSA form and no new memory model is needed. It is also what the rest of the language does with lists.

## Not decided here
- Capture by reference, for code that needs a counter shared between calls.
- Anonymous function syntax (`fn(x: tam): tam`) and its keyword.
- Recursion through a closure's own name.

## Consequences
- The verifier must check captured operands like call arguments.
- Serialization gains captured values in function value types.
- The first implementation will support only the simplest case: a nested named function that captures read-only values. Everything else is a LowerError, as now.

## What 0.43.0 implements
- A function written inside another function captures the values visible where it is written. The captured values are copies taken at that moment.
- Writing a captured variable inside the nested function is refused when the function is defined.
- Each call gets a fresh copy of the captured values, so changes made inside one call do not carry over to the next.
- The interpreter runs these programs. Since 0.44.0 the lowered subset does too: the nested function is lifted to a top-level function whose first parameters are the captured values, and a `make_closure` instruction builds the closure value where the function is written. A call through the value adds the captured values in front of the arguments.

## Deviations from the proposal (deliberate, for this narrow step)
- The function captures every value visible at its definition, not only the names its body uses. This is simpler and gives the same results, but it copies more than needed.
- A nested function cannot call itself by name (refused by both engines).
- Anonymous functions and capture by reference are still open.
