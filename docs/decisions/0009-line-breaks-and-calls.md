# 0009: a `(` on a new line starts a new statement

Status: accepted (0.48.0).

## Decision
A `(` continues a call only when it is on the same line as the expression before it. In `ver()(3)`, the second call is part of the first statement. When `(` starts a new line, it begins a new statement:

```
yazdır(ver()
(3))           // still one statement: the `(` is inside the argument list

let r = ver()
(3)            // syntax error: a statement cannot start with `(`
```

## Why
- Before this change, the second line was read as a call on the first call's result, which was surprising and not what most code means.
- The rule uses only the line break. The grammar still has no statement terminator, and no `;` is needed.
- Calls with arguments spread over several lines are unchanged: the `(` after a name or after `fn` is always on the same line.

## Consequences
- A line that starts with `(` after a finished statement is a syntax error that names the line. Nothing is called by accident.
- No statement in CAN starts with `(`, so this does not remove any valid program.
