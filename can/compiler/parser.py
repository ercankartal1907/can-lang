"""Parser: tokens to an AST. Enforces the parse-depth and token limits."""
from __future__ import annotations
from typing import Any, List
from ..errors import CANError, located
from ..security import SecurityPolicy
from .ast import Expr, Stmt
from .lexer import KEYWORDS, TOKEN_RE, Token, lex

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
        if self.match("PRINT"):
            if self.match("("):
                e = self.expression(); self.expect(")")
            else: e = self.expression()
            return Stmt("print", expr=e)
        if self.match("IF"):
            cond = self.expression()
            body = self.block(stop_at_else=True)
            other = []
            if self._else_pending and self.match("ELSE"):
                other = self.block()
            # no else: block(stop_at_else=True) already consumed END (and the next `değilse` is an outer one)
            return Stmt("if", expr=cond, body=body, otherwise=other)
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
            name = self.take().value; self.take()
            index = self.expression(); self.expect("]", "']' bekleniyordu")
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
        # assignment and standalone function/builtin calls
        if self.check("IDENT") and self.t[self.i+1].kind == "=":
            name = self.take().value; self.take()
            return Stmt("assign", name=name, expr=self.expression())
        if self.check("IDENT") and self.t[self.i+1].kind == "(":
            return Stmt("expr", expr=self.expression())
        raise CANError(f"{self.peek().line}. satır: Beklenmeyen ifade: {self.peek().value!r}")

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
            while not self.check("END") and not self.check("EOF") and not (stop_at_else and self.check("ELSE")):
                self._flatten(self.statement(), body)
        finally:
            self._nesting -= 1
        stopped = stop_at_else and self.check("ELSE")
        if not stopped:
            self.expect("END", "'son' veya 'end' ile blok kapatılmalı")
        self._else_pending = stopped
        return body

    PRECEDENCE = {"OR":1, "AND":2, "==":3, "!=":3, "<":3, ">":3, "<=":3, ">=":3,
                  "+":4, "-":4, "*":5, "/":5, "%":5}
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
            if self.match("("):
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
                index = self.expression()
                self.expect("]")
                left = Expr("index", left=left, right=index)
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

