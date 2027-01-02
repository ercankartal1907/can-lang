"""Parser: tokens to an AST. Enforces the parse-depth and token limits."""
from __future__ import annotations
from typing import Any, List
from ..errors import CANError, located
from ..security import SecurityPolicy
from .ast import MAX_INT, SLICE, Expr, Stmt
from .lexer import KEYWORDS, TOKEN_RE, Token, lex

_CHANGES = {"+", "-", "*", "/", "//", "%"}          # `x += v` and the others (2.18.19, decision 0146)

class Parser:
    def __init__(self, tokens, max_depth=128):
        self.t = tokens
        self.i = 0
        self.max_depth = max_depth
        self.parse_depth = 0

    def peek(self): return self.t[self.i]
    def check(self, kind): return self.peek().kind == kind
    def take(self): tok = self.peek(); self.i += 1; return tok
    def match(self, *kinds):
        if self.peek().kind in kinds: return self.take()
        return None
    def expect(self, kind, message=None):
        if not self.check(kind):
            tok = self.peek()
            raise CANError(f"{tok.line}. satır: {message or (kind + ' bekleniyordu')}; bulunan: {tok.value!r}")
        return self.take()

    _for_counter = 0
    _loops = 0

    def _loop_body(self):
        self._loops += 1
        try:
            return self.block()
        finally:
            self._loops -= 1

    _lambda_counter = 0

    def _call_follows(self):
        """A `(` continues a call only on the same line; on a new line it starts a new statement (0.48.0)."""
        return self.check("(") and self.i > 0 and self.t[self.i].line == self.t[self.i - 1].line


    def _anonymous_function(self):
        """`fn(params): type ... end` used as a value (0.45.0, decision 0007)."""
        tok = self.take()
        self.expect("(")
        params, param_types = [], []
        if not self.check(")"):
            self._param(params, param_types)
            while self.match(","): self._param(params, param_types)
        self.expect(")")
        return_type = None
        if self.match(":"):
            return_type = self._type_name("Dönüş tipi bekleniyordu")
        Parser._lambda_counter += 1
        body = self._function_body()
        stmt = Stmt("fn", name=f"__lambda{Parser._lambda_counter}", params=params, body=body,
                    param_types=param_types, return_type=return_type, line=tok.line, col=tok.col)
        return Expr("lambda", stmt, line=tok.line, col=tok.col)

    def _function_body(self):
        saved, self._loops = self._loops, 0
        try:
            return self.block()
        finally:
            self._loops = saved

    def _for_each(self, tok):
        """`her x içinde xs ... son` is rewritten into ordinary statements (see docs/decisions/0001)."""
        var = self.expect("IDENT", "Döngü değişkeni bekleniyordu").value
        self.expect("IN", "'içinde' ya da 'in' bekleniyordu")
        iterable = self.expression()
        if self.match(":"): return self._counting_loop(tok, var, iterable)
        body = self._loop_body()
        Parser._for_counter += 1
        n = Parser._for_counter
        seq, idx = f"__liste{n}", f"__indeks{n}"

        def at(node):
            node.line, node.col = tok.line, tok.col
            return node

        def name(value):
            return at(Expr("variable", value))

        def number(value):
            return at(Expr("literal", value))

        cond = at(Expr("binary", "<", left=name(idx),
                       right=at(Expr("call", "uzunluk", args=[name(seq)]))))
        element = at(Expr("index", left=name(seq), right=name(idx)))
        step = at(Stmt("assign", name=idx, expr=at(Expr("binary", "+", left=name(idx), right=number(1)))))
        # the index is advanced first, so `devam` (continue) cannot skip the advance
        loop = at(Stmt("while", expr=cond,
                       body=[at(Stmt("let", name=var, expr=element)), step] + body))
        return at(Stmt("sequence", body=[
            at(Stmt("let", name=seq, expr=iterable)),
            at(Stmt("let", name=idx, expr=number(0))),
            loop,
        ]))

    def _counting_loop(self, tok, var, first):
        """`her i içinde a:b` and `a:b:adım` count from a up to (not including) b (decision 0146)."""
        last, step = self.expression(), 1
        if self.match(":"):
            sign = -1 if self.match("-") else 1
            step = self.take().value if self.check("NUMBER") else 0
            if not isinstance(step, int) or not step: raise CANError(located("adım sıfırdan farklı bir tam sayı olmalı, örneğin 10:0:-1.", tok.line, tok.col))
            step *= sign
        body = self._loop_body()
        Parser._for_counter += 1
        end, at_, n = f"__bitiş{Parser._for_counter}", f"__sayaç{Parser._for_counter}", lambda node: self._placed(node, tok)
        return Stmt("sequence", body=[
            n(Stmt("let", name=end, expr=last)), n(Stmt("let", name=at_, expr=first)),
            n(Stmt("while", expr=n(Expr("binary", "<" if step > 0 else ">", left=n(Expr("variable", at_)), right=n(Expr("variable", end)))), body=[
                n(Stmt("let", name=var, expr=n(Expr("variable", at_)))),
                n(Stmt("assign", name=at_, expr=n(Expr("binary", "+", left=n(Expr("variable", at_)), right=n(Expr("literal", step)))))), *body]))])

    @staticmethod
    def _placed(node, tok):
        node.line, node.col = tok.line, tok.col
        return node

    def _at_change(self, i):
        return self.t[i].kind in _CHANGES and self.t[i+1].kind == "="

    def _deep_assign(self, tok, steps):
        """`xs[i].x = v`, `p.xs[i] = v`, `m[y][x] = v` are rewritten into ordinary statements: take the inner value out, change
        it, put it back (decision 0143). `steps`: what is read so far, an index expression or a list of field names."""
        while not self.check("=") and not self._at_change(self.i):
            if self.match("["): steps.append(self.expression()); self.expect("]", "']' bekleniyordu")
            else:
                self.expect(".", "'=' bekleniyordu")
                field = self.expect("IDENT", "Alan adı bekleniyordu").value
                if steps and isinstance(steps[-1], list): steps[-1].append(field)
                else: steps.append([field])
        change_by = self.take() if self._at_change(self.i) else None
        self.take()
        value, out = self.expression(), []

        def at(node):
            node.line, node.col = tok.line, tok.col
            return node

        def keep(expr, word):
            Parser._for_counter += 1
            out.append(at(Stmt("let", name=f"__{word}{Parser._for_counter}", expr=expr)))
            return out[-1].name

        def change(name, step, expr):
            return at(Stmt("field_assign" if isinstance(step, list) else "index_assign", name=name, index=step, expr=expr))

        for k, step in enumerate(steps):
            if not isinstance(step, list) and step.kind != "literal": steps[k] = at(Expr("variable", keep(step, "sıra")))
        names = [tok.value]

        def read(step):
            inner = at(Expr("variable", names[-1]))
            for part in step if isinstance(step, list) else [step]:
                inner = at(Expr("field", part, left=inner) if isinstance(step, list) else Expr("index", left=inner, right=part))
            return inner

        for step in steps[:-1]: names.append(keep(read(step), "iç"))
        if change_by: value = at(Expr("binary", change_by.kind, left=read(steps[-1]), right=value))
        out.append(change(names[-1], steps[-1], value))
        for k in range(len(steps) - 2, -1, -1): out.append(change(names[k], steps[k], at(Expr("variable", names[k + 1]))))
        return Stmt("sequence", body=out)

    def _flatten(self, stmt, out):
        if stmt.kind == "sequence":
            out.extend(stmt.body)
        else:
            out.append(stmt)

    def parse(self):
        out = []
        while not self.check("EOF"):
            self._flatten(self.statement(), out)
        return out

    def statement(self):
        self.parse_depth += 1
        if self.parse_depth > self.max_depth:
            self.parse_depth -= 1
            raise CANError("İç içe blok derinliği güvenlik sınırını aştı.")
        tok = self.peek()
        try:
            stmt = self._statement()
            stmt.line, stmt.col = tok.line, tok.col
            return stmt
        finally:
            self.parse_depth -= 1

    def _statement(self):
        if self.check("("):  # no statement starts with `(`: a new-line `(` never continues a call (0.48.0)
            tok = self.peek()
            raise CANError(located("bir deyim '(' ile başlayamaz; önceki satırdaki çağrıyı kontrol edin.",
                                   tok.line, tok.col))
        if self.match("IMPORT"):
            return Stmt("import", name=self.expect("STRING", "İçe aktarılacak dosya adı (metin) bekleniyordu").value)
        if self.check("RECORD"):
            return self._record(self.take())
        if self.match("LET"):
            name = self.expect("IDENT", "Değişken adı bekleniyordu").value
            declared_type = None
            if self.match(":"):
                declared_type = self._type_name("Veri tipi bekleniyordu")
            self.expect("=", "'=' bekleniyordu")
            return Stmt("let", name=name, expr=self.expression(), declared_type=declared_type)
        if self.check("PRINT"):
            tok = self.take()
            if self.match("("):
                e = self.expression()
                if self.check(","):                                  # yazdır(a, b): one line, a space between the values
                    e = self._as_text(e, tok)
                    while self.match(","):
                        e = self._placed(Expr("binary", "+", left=e, right=self._placed(Expr("literal", " "), tok)), tok)
                        e = self._placed(Expr("binary", "+", left=e, right=self._as_text(self.expression(), tok)), tok)
                self.expect(")")
            else: e = self.expression()
            return Stmt("print", expr=e)
        if self.match("IF"):
            return self._if_rest()
        if self.check("FOR"):
            tok = self.take()
            return self._for_each(tok)
        if self.check("BREAK") or self.check("CONTINUE"):
            tok = self.take()
            if self._loops == 0:
                raise CANError(located("kır ve devam yalnızca bir döngü içinde kullanılabilir.", tok.line, tok.col))
            return Stmt("break" if tok.kind == "BREAK" else "continue", line=tok.line, col=tok.col)
        if self.match("WHILE"):
            cond = self.expression()
            return Stmt("while", expr=cond, body=self._loop_body())
        if self.match("FN"):
            name = self.expect("IDENT", "Fonksiyon adı bekleniyordu").value
            self.expect("(")
            params, param_types = [], []
            if not self.check(")"):
                self._param(params, param_types)
                while self.match(","): self._param(params, param_types)
            self.expect(")")
            return_type = None
            if self.match(":"):
                return_type = self._type_name("Dönüş tipi bekleniyordu")
            return Stmt("fn", name=name, params=params, body=self._function_body(),
                        param_types=param_types, return_type=return_type)
        if self.match("RETURN"):
            return Stmt("return", expr=self.expression())
        # index assignment: xs[i] = v  (value semantics: the variable gets a new list)
        if self.check("IDENT") and self.t[self.i+1].kind == "[":
            root = self.take(); name = root.value; self.take()
            index = self.expression(); self.expect("]", "']' bekleniyordu")
            if self.check("[") or self.check(".") or self._at_change(self.i): return self._deep_assign(root, [index])
            self.expect("=", "'=' bekleniyordu")
            return Stmt("index_assign", name=name, index=index, expr=self.expression())
        # field assignment: p.x = v, p.a.b = v  (value semantics: the variable gets a new record)
        if self.check("IDENT") and self.t[self.i+1].kind == ".":
            j = self.i
            while self.t[j].kind == "IDENT" and self.t[j+1].kind == ".":
                j += 2
            if self.t[j].kind == "IDENT" and self.t[j+1].kind == "=":
                name = self.take().value
                path = []
                while self.match("."):
                    path.append(self.expect("IDENT", "Alan adı bekleniyordu").value)
                self.expect("=", "'=' bekleniyordu")
                return Stmt("field_assign", name=name, index=path, expr=self.expression())
            if self.t[j].kind == "IDENT" and (self.t[j+1].kind == "[" or self._at_change(j + 1)): return self._deep_assign(self.take(), [])
        # assignment and standalone function/builtin calls
        if self.check("IDENT") and self.t[self.i+1].kind == "=":
            name = self.take().value; self.take()
            return Stmt("assign", name=name, expr=self.expression())
        if self.check("IDENT") and self._at_change(self.i + 1):
            root, op = self.take(), self.take()
            self.take()
            return Stmt("assign", name=root.value, expr=self._placed(Expr("binary", op.kind, left=self._placed(Expr("variable", root.value), root), right=self.expression()), root))
        if self.check("IDENT") and self.t[self.i+1].kind == "(":
            return Stmt("expr", expr=self.expression())
        raise CANError(f"{self.peek().line}. satır: Beklenmeyen ifade: {self.peek().value!r}")

    def _if_rest(self):
        """Condition, body and what follows, up to the one `son` that ends the whole chain."""
        cond = self.expression()
        body = self.block(stop_at_else=True)
        other = []
        if self._else_pending:
            tok = self.take()
            if tok.kind == "ELSE": other = self.block()
            else:                                                   # yoksa eğer ... / elif ...
                self.match("IF")
                self.parse_depth += 1
                if self.parse_depth > self.max_depth: raise CANError("İç içe blok derinliği güvenlik sınırını aştı.")
                try: other = [self._placed(self._if_rest(), tok)]
                finally: self.parse_depth -= 1
        # no else: block(stop_at_else=True) already consumed END (and the next `değilse` is an outer one)
        return Stmt("if", expr=cond, body=body, otherwise=other)

    def _at_else(self):
        """In front of `değilse`, `yoksa eğer` or `elif`? The last two are ordinary names everywhere else."""
        tok, after = self.peek(), self.t[min(self.i + 1, len(self.t) - 1)].kind
        if tok.kind == "ELSE": return True
        if tok.kind != "IDENT": return False
        return tok.value == "yoksa" and after == "IF" or tok.value == "elif" and after not in ("=", "[", ".", *_CHANGES) and not (after == "(" and self._defines("elif"))

    def _defines(self, name):
        return any(a.kind == "FN" and b.value == name for a, b in zip(self.t, self.t[1:]))

    def _as_text(self, e, tok):
        return e if e.kind == "literal" and isinstance(e.value, str) else self._placed(Expr("call", "metin_yap", args=[e]), tok)

    def _filled_text(self, tok):
        """f"Puan: {p}": the values in braces, as text (decision 0146). `{{` and `}}` are plain braces."""
        text, parts, plain, i = tok.value, [], "", 0

        def bad(why): return CANError(f"{tok.line}. satır: {why}")
        while i < len(text):
            if text[i:i+2] in ("{{", "}}"): plain += text[i]; i += 2; continue
            if text[i] == "}": raise bad("f\"...\" içinde tek başına } var; süslü ayraç yazmak için }} yaz.")
            if text[i] != "{": plain += text[i]; i += 1; continue
            end, deep, quote = i + 1, 0, ""
            while end < len(text) and (deep or quote or text[end] != "}"):
                c = text[end]
                if quote: quote = "" if c == quote else quote
                elif c in "\"'": quote = c
                else: deep += (c in "[({") - (c in "])}")
                end += 1
            if end == len(text) or not text[i+1:end].strip(): raise bad("f\"...\" içinde { ile } arasına bir değer yazılmalı.")
            inner = lex(text[i+1:end])
            for t in inner: t.line, t.col = tok.line, tok.col
            part = Parser(inner, max(1, self.max_depth - self.parse_depth))
            value = part.expression()
            if not part.check("EOF"): raise bad(f"f\"...\" içindeki {text[i:end+1]} tek bir değer olmalı.")
            if plain: parts.append(self._placed(Expr("literal", plain), tok)); plain = ""
            parts.append(self._as_text(value, tok)); i = end + 1
        if plain or not parts: parts.append(self._placed(Expr("literal", plain), tok))
        out = parts[0]
        for p in parts[1:]: out = self._placed(Expr("binary", "+", left=out, right=p), tok)
        return out

    def _param(self, params, param_types):
        params.append(self.expect("IDENT").value)
        declared = None
        if self.match(":"):
            declared = self._type_name("Parametre tipi bekleniyordu")
        param_types.append(declared)

    _TYPE_CANON = {"int": "tam", "integer": "tam", "float": "ondalık", "decimal": "ondalık",
                   "bool": "mantıksal", "boolean": "mantıksal", "text": "metin", "string": "metin"}

    def _type_name(self, message):
        """A type name, written as its Turkish name: `int` reads as `tam`."""
        written = self.expect("IDENT", message).value
        name = written.lower()
        if name in ("işlev", "function") and self.check("("):
            self.take()
            params = []
            if not self.check(")"):
                params.append(self._type_name(message))
                while self.match(","):
                    params.append(self._type_name(message))
            self.expect(")", "')' bekleniyordu")
            self.expect(":", "işlev dönüş tipi için ':' bekleniyordu")
            return f"işlev({','.join(params)}):{self._type_name(message)}"
        if name in ("sonuç", "result") and self.check("["):
            self.take()
            element = self.expect("IDENT", "Sonuç değer tipi bekleniyordu").value.lower()
            self.expect("]", "']' bekleniyordu")
            return f"sonuç[{self._TYPE_CANON.get(element, element)}]"
        if name in ("sözlük", "map") and self.check("["):
            self.take()
            key = self._type_name("Sözlük anahtar tipi bekleniyordu")
            self.expect(",", "',' bekleniyordu")
            value = self._type_name("Sözlük değer tipi bekleniyordu")
            self.expect("]", "']' bekleniyordu")
            return f"sözlük[{key},{value}]"
        if name in ("liste", "list") and self.check("["):
            self.take()
            element = self._type_name("Liste eleman tipi bekleniyordu")
            self.expect("]", "']' bekleniyordu")
            return f"liste[{element}]"
        return self._TYPE_CANON.get(name, name if name in self._KNOWN_TYPE_WORDS else written)

    _KNOWN_TYPE_WORDS = frozenset({"tam", "ondalık", "mantıksal", "metin", "str", "liste", "list", "sonuç", "result", "sözlük", "map",
                                   "u8", "u16", "u32", "i8", "i16", "i32"})

    def _record(self, tok):
        """`kayıt Ad ... son`: one `ad: tür` line per field (0.77.0, decision 0019)."""
        if self._nesting:
            raise CANError(located("kayıt yalnızca dosyanın en üst düzeyinde tanımlanabilir.", tok.line, tok.col))
        name = self.expect("IDENT", "Kayıt adı bekleniyordu").value
        fields, types = [], []
        while not self.check("END"):
            if self.check("EOF"):
                self.expect("END", "'son' veya 'end' ile kayıt kapatılmalı")
            fields.append(self.expect("IDENT", "Alan adı bekleniyordu").value)
            self.expect(":", "alan adından sonra ':' ve tür bekleniyordu")
            types.append(self._type_name("Alan türü bekleniyordu"))
        self.take()
        return Stmt("record", name=name, params=fields, param_types=types, line=tok.line, col=tok.col)

    _nesting = 0
    _else_pending = False   # set by block(): True when it stopped in front of this `if`'s own `değilse`

    def block(self, stop_at_else=False):
        body = []
        self._nesting += 1
        try:
            while not self.check("END") and not self.check("EOF") and not (stop_at_else and self._at_else()):
                self._flatten(self.statement(), body)
        finally:
            self._nesting -= 1
        stopped = stop_at_else and self._at_else()
        if not stopped:
            self.expect("END", "'son' veya 'end' ile blok kapatılmalı")
        self._else_pending = stopped
        return body

    PRECEDENCE = {"OR":1, "AND":2, "==":3, "!=":3, "<":3, ">":3, "<=":3, ">=":3,
                  "+":4, "-":4, "*":5, "/":5, "//":5, "%":5}
    def expression(self, minp=0):
        self.parse_depth += 1
        if self.parse_depth > self.max_depth:
            self.parse_depth -= 1
            raise CANError("İfade derinliği güvenlik sınırını aştı.")
        tok = self.peek()
        try:
            node = self._expression(minp)
            if not node.line:
                node.line, node.col = tok.line, tok.col
            return node
        finally:
            self.parse_depth -= 1

    def _expression(self, minp=0):
        if self.match("NOT"):
            left = Expr("unary", "not", self.expression(6))
        elif self.match("-"):
            left = Expr("unary", "-", self.expression(6))
        elif self.match("TRUE"): left = Expr("literal", True)
        elif self.match("FALSE"): left = Expr("literal", False)
        elif self.match("NULL"): left = Expr("literal", None)
        elif self.check("FN"):
            left = self._anonymous_function()
            if self._call_follows() and self.match("("):  # called in place: (fn(x: tam): tam ... end)(3)  (0.46.0)
                args = []
                if not self.check(")"):
                    args.append(self.expression())
                    while self.match(","): args.append(self.expression())
                self.expect(")", "')' bekleniyordu")
                left = Expr("apply", None, left=left, args=args)
        elif self.check("NUMBER") or self.check("STRING"):
            tok = self.take(); left = Expr("literal", tok.value)
        elif self.match("{"):
            items = []
            if not self.check("}"):
                items.append(self.expression())
                self.expect(":", "sözlük girişinde ':' bekleniyordu")
                items.append(self.expression())
                while self.match(","):
                    items.append(self.expression())
                    self.expect(":", "sözlük girişinde ':' bekleniyordu")
                    items.append(self.expression())
            self.expect("}", "'}' bekleniyordu")
            left = Expr("map", args=items)
        elif self.match("["):
            items = []
            if not self.check("]"):
                items.append(self.expression())
                while self.match(","): items.append(self.expression())
            self.expect("]")
            left = Expr("list", args=items)
        elif self.match("("):
            left = self.expression(); self.expect(")")
            if left.kind == "lambda" and self._call_follows() and self.match("("):  # (fn ... end)(3)  (0.46.0)
                args = []
                if not self.check(")"):
                    args.append(self.expression())
                    while self.match(","): args.append(self.expression())
                self.expect(")", "')' bekleniyordu")
                left = Expr("apply", None, left=left, args=args)
        elif self.check("IDENT"):
            name = self.take().value
            if name == "f" and self.check("STRING"): left = self._filled_text(self.take())
            elif self.match("("):
                args = []
                if not self.check(")"):
                    args.append(self.expression())
                    while self.match(","): args.append(self.expression())
                self.expect(")")
                left = Expr("call", name, args=args)
            else: left = Expr("variable", name)
        else:
            raise CANError(f"{self.peek().line}. satır: Değer bekleniyordu.")
        # a call on the result of a call: ver()(3) (0.47.0, decision 0008)
        while left.kind in ("call", "apply") and self._call_follows():
            self.take()
            args = []
            if not self.check(")"):
                args.append(self.expression())
                while self.match(","): args.append(self.expression())
            self.expect(")", "')' bekleniyordu")
            left = Expr("apply", None, left=left, args=args)
        while self.check("[") or self.check("."):
            if self.match("["):
                start = Expr("literal", 0) if self.check(":") else self.expression()
                if self.match(":"):                              # m[a:b]: a call of the built-in SLICE (2.18.18, decision 0143)
                    stop = Expr("literal", MAX_INT) if self.check("]") else self.expression()
                    left = Expr("call", SLICE, args=[left, start, stop])
                else: left = Expr("index", left=left, right=start)
                self.expect("]")
            else:
                dot = self.take()
                field = self.expect("IDENT", "Alan adı bekleniyordu")
                left = Expr("field", field.value, left=left, line=dot.line, col=dot.col)
        while True:
            op = self.peek().kind
            prec = self.PRECEDENCE.get(op, -1)
            if prec < minp: break
            self.take()
            right = self.expression(prec + 1)
            left = Expr("binary", op, left, right)
        return left

