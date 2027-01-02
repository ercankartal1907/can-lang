# 0024 — Modules: records and constants in imports, private names

Status: accepted (0.82.0)

## Why
A library that can only hold functions cannot share a data type. Records and constants have to travel with the functions, and a library needs a way to keep its helpers to itself.

## What
- An imported file may now hold, besides functions and further imports: record definitions, and constants. A constant is a top-level `değişken` whose value is a literal: a number, text, bool, `-number`, or a list or map of such. Any other top-level code in an imported file is still an error, so importing never runs code.
- Names are shared in one namespace. A function, record or constant name may be defined once across all files; a second definition is an error that names both files. A top-level `değişken` of the main file may not reuse the name of an imported constant.
- A name that starts with `_` is private to the file that defines it (function, record or constant). No other file may use that name for anything, not even for a local variable; the error names the owner file. Two files cannot both define the same `_` name.
- The check reads the tokens of each file, so a `_` word inside a text literal is not a use.
- Imported constants are values for the main program. Functions still see only their own parameters and locals (on every engine), so a library function cannot read a library constant.

The working example is the project `examples/acceptance/moduller/`: `geo.can` defines the record `Nokta`, the constant `ORIJIN_ADI`, the private helper `_kare` and the public function `uzaklık_kare`; `main.can` imports it, prints the constant, calls `uzaklık_kare(Nokta(0, 0), Nokta(3, 4))` (25) and would be refused if it called `_kare`. (It is a project, not an inline example, because the decision-example test runs one file without a project root.)

## How
- Imports are still expanded before the program runs, so the interpreter and lowering see one ordinary program. Imported definitions come first, in import order, so a record may use records of the files it imports.
- No new IR or bytecode.

## Not decided here
- Namespaces or qualified names (`geo.Nokta`), selective imports, `public`/`private` keywords, constants that functions can read, packages and versions.
