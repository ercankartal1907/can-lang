# 0020: result values (`sonuç[T]`)

Status: accepted (0.78.0).

## Decision
A `sonuç[T]` (English: `result[T]`) holds either a value of type `T` or an error text. `T` is `tam`, `ondalık`, `mantıksal` or `metin`. A function that can fail returns a result instead of stopping the program.

- `tamam(x)` (English: `ok`) makes a successful result; its type is `sonuç[T]` where `T` is the type of `x`.
- `hata("neden")` (English: `err`) makes a failed result. It has no `T` of its own: it takes it from where it is used, which is a `return` in a function with a declared result type, a variable with a declared type (`let r: sonuç[tam] = hata("x")`), an assignment, or an argument whose parameter type is declared. Anywhere else, the interpreter accepts it and lowering refuses it (so the program runs on the interpreter).
- `başarılı(r)` (`is_ok`) is `doğru` for a successful result.
- `değer(r)` (`value`) is the value of a successful result. On a failed result it is an error.
- `hata_metni(r)` (`error_text`) is the error text of a failed result. On a successful result it is an error.
- `tam_dene(metin)` (`try_int`) and `ondalık_dene(metin)` (`try_float`) convert a text like `tam_sayı` and `ondalık_sayı`, but return a failed result (with the text `Tam sayıya dönüştürülemedi.` / `Ondalık sayıya dönüştürülemedi.`) instead of stopping.
- Two results of the same type compare with `==` and `!=`; there is no ordering. A result prints as `tamam(5)` or `hata('neden')`. `tür(r)` is `result`.

These names win over a user function of the same name, as built-ins do, and cannot be record names.

The example shows a function that can fail, and the two conversions:

    fonksiyon ters(x: ondalık): sonuç[ondalık]
        eğer x == 0.0
            döndür hata("sıfıra bölme")
        son
        döndür tamam(1.0 / x)
    son
    değişken r = ters(4.0)
    yazdır(başarılı(r))
    yazdır(değer(r))
    yazdır(ters(0.0))
    yazdır(hata_metni(ters(0.0)))
    değişken s = tam_dene("42")
    eğer başarılı(s)
        yazdır(değer(s) + 1)
    son
    yazdır(tam_dene("abc"))
    yazdır(tam_dene("abc") == tam_dene("x"))

## How
- CAN IR: a `result` type with the value type as its element. Operations: `result_ok`, `result_err` (both carry the result type), `result_is_ok`, `result_value`, `result_error`, `try_int`, `try_float`. Bytecode: `MKOK`, `MKERR`, `ISOK`, `RVAL`, `RERR`, `TRY`.
- One value class (`Result`) and one text form for all engines.

## Not decided here
- Results of records or lists, results inside records or lists.
- Failed file reads and failed input (`dosya_oku`, `tam_oku`) still stop the program; result versions of them come with a later step.
- A short way to pass a failure on (`?`).
