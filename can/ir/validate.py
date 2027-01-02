"""CAN IR verifier. Run before any evaluator, bytecode or native backend sees a module.

Rules:
- known IR version; unique function, block and value names; SSA (one definition per name)
- every block ends in exactly one terminator; no terminator mid-block
- operand kinds and counts match the opcode; operand types match (arithmetic,
  comparison, logic, branch conditions, call arguments, return value)
- `phi` is at the start of a non-entry block; its incoming blocks are exactly the
  block's predecessors; each incoming value has the phi's type
- undefined values are rejected; constant division by zero is rejected
- integer literals must fit their width (overflow policy: reject)
- call targets exist with matching arity and types; capabilities must be known

Known limit: no dominance analysis. A plain use must come after its definition in
block order. Phi incoming values are checked against the whole function, so loop
back edges work.
"""
from __future__ import annotations

import math

from ..security import KNOWN_CAPABILITIES
from .core import (
    ALLOWED_OPCODES, BIT_OPS, CAN_IR_VERSION, MAX_INT_BITS, TERMINATORS,
    BlockRef, CANBasicBlock, CANFunction, CANInstruction, CANModule, CANType,
    FuncRef, IRValidationError, Literal, SysRef, TypeKind, TypeOperand, VarRef,
)
from .syscalls import SYSCALLS

_BOOL = CANType(TypeKind.BOOL)
_INT = CANType(TypeKind.INT, "", 64, True)

_ELEMENT_KINDS = frozenset({TypeKind.INT, TypeKind.FLOAT, TypeKind.BOOL, TypeKind.STRING})
_LIST_ELEMENT_KINDS = _ELEMENT_KINDS | {TypeKind.ARRAY, TypeKind.STRUCT, TypeKind.MAP}
_KEY_KINDS = frozenset({TypeKind.INT, TypeKind.STRING})  # 0.80.0, decision 0022
_FLOAT = CANType(TypeKind.FLOAT, "", 64, True)
_TEXT = CANType(TypeKind.STRING)
_CONVERT_FROM = {
    "to_text": _ELEMENT_KINDS | {TypeKind.ARRAY, TypeKind.STRUCT, TypeKind.RESULT, TypeKind.MAP},
    "to_int": frozenset({TypeKind.INT, TypeKind.FLOAT, TypeKind.BOOL, TypeKind.STRING}),
    "to_float": frozenset({TypeKind.INT, TypeKind.FLOAT, TypeKind.BOOL, TypeKind.STRING}),
    "text_upper": frozenset({TypeKind.STRING}),
    "text_trim": frozenset({TypeKind.STRING}),
    "text_lower": frozenset({TypeKind.STRING}),
}
_CONVERT_TO = {"to_text": _TEXT, "to_int": _INT, "to_float": _FLOAT, "text_upper": _TEXT, "text_lower": _TEXT, "text_trim": _TEXT}
_ARITH = frozenset({"add", "sub", "mul", "div"})
_ORDER = frozenset({"lt", "le", "gt", "ge"})
_EQUALITY = frozenset({"eq", "ne"})
_LOGIC = frozenset({"and", "or"})
_NUMERIC = frozenset({TypeKind.INT, TypeKind.FLOAT})
_FLOAT_BITS = frozenset({32, 64})


def _fail(message: str) -> None:
    raise IRValidationError(message)


def validate_module(module: CANModule) -> None:
    if not isinstance(module, CANModule):
        _fail("Modül CANModule türünde değil.")
    if module.ir_version != CAN_IR_VERSION:
        _fail(f"Desteklenmeyen IR sürümü: {module.ir_version}")
    if not isinstance(module.name, str) or not module.name:
        _fail("Modül adı boş olamaz.")

    unknown = set(module.capabilities) - KNOWN_CAPABILITIES
    if unknown:
        _fail("Bilinmeyen yetenek bildirimi: " + ", ".join(sorted(unknown)))

    for name, literal in module.constants.items():
        if not isinstance(name, str) or not name:
            _fail("Sabit adı boş olamaz.")
        if not isinstance(literal, Literal):
            _fail(f"Sabit {name} bir Literal değil.")
        _check_literal(literal, f"sabit {name}")

    functions: dict[str, CANFunction] = {}
    for function in module.functions:
        if function.name in functions:
            _fail(f"Yinelenen fonksiyon: {function.name}")
        functions[function.name] = function

    for function in module.functions:
        _validate_function(function, module, functions)
        # a function value must name a real function with exactly the signature it claims
        for block in function.blocks:
            for ins in block.instructions:
                for operand in ins.operands:
                    if isinstance(operand, Literal) and operand.type.kind is TypeKind.FUNCTION:
                        target = functions.get(operand.value)
                        if target is None:
                            _fail(f"{function.name}: işlev değeri tanımsız fonksiyonu gösteriyor: {operand.value}")
                        expected = (tuple(p for _, p in target.parameters), target.return_type)
                        if operand.type.signature != expected:
                            _fail(f"{function.name}: {operand.value} işlevinin imzası değer türüyle uyuşmuyor.")


def _check_type(ctype: CANType, where: str) -> None:
    if not isinstance(ctype, CANType) or not isinstance(ctype.kind, TypeKind):
        _fail(f"{where}: geçersiz tür.")
    if ctype.kind is TypeKind.UNKNOWN:
        _fail(f"{where}: bilinmeyen tür kullanılamaz.")
    if ctype.kind is TypeKind.INT and not (0 < ctype.bits <= MAX_INT_BITS):
        _fail(f"{where}: tam sayı genişliği 1..{MAX_INT_BITS} aralığında olmalı.")
    if ctype.kind is TypeKind.FLOAT and ctype.bits not in _FLOAT_BITS:
        _fail(f"{where}: ondalık genişliği 32 veya 64 olmalı.")
    if ctype.kind is TypeKind.FUNCTION:
        _check_function_type(ctype, where)
    if ctype.kind is TypeKind.ARRAY:
        if ctype.element is None or ctype.element.kind not in _LIST_ELEMENT_KINDS:
            _fail(f"{where}: liste elemanı yalnızca tam sayı, ondalık, mantıksal, metin, liste veya kayıt olabilir.")
        _check_type(ctype.element, f"{where} eleman")
    if ctype.kind is TypeKind.STRUCT:
        _check_struct_type(ctype, where)
    if ctype.kind is TypeKind.MAP:
        if ctype.key is None or ctype.key.kind not in _KEY_KINDS:
            _fail(f"{where}: sözlük anahtarı yalnızca tam sayı veya metin olabilir.")
        if ctype.element is None or ctype.element.kind not in _LIST_ELEMENT_KINDS:
            _fail(f"{where}: sözlük değeri yalnızca tam sayı, ondalık, mantıksal, metin, liste, kayıt veya sözlük olabilir.")
        _check_type(ctype.key, f"{where} anahtar")
        _check_type(ctype.element, f"{where} değer")
    if ctype.kind is TypeKind.RESULT:
        if ctype.element is None or ctype.element.kind not in _ELEMENT_KINDS:
            _fail(f"{where}: sonuç türünün değeri yalnızca tam sayı, ondalık, mantıksal veya metin olabilir.")
        _check_type(ctype.element, f"{where} sonuç değeri")


_FIELD_KINDS = frozenset({TypeKind.INT, TypeKind.FLOAT, TypeKind.BOOL, TypeKind.STRING, TypeKind.ARRAY,
                          TypeKind.STRUCT, TypeKind.MAP})


def _check_struct_type(ctype: CANType, where: str) -> None:
    """A record type: a name and at least one uniquely named field (0.77.0, decision 0019)."""
    if not isinstance(ctype.name, str) or not ctype.name:
        _fail(f"{where}: kayıt türünün adı boş olamaz.")
    fields = ctype.fields
    if not isinstance(fields, tuple) or not fields:
        _fail(f"{where}: {ctype.name} kaydının en az bir alanı olmalı.")
    seen = set()
    for item in fields:
        if not (isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], str) and item[0]
                and isinstance(item[1], CANType)):
            _fail(f"{where}: {ctype.name} kaydının alan listesi bozuk.")
        if item[0] in seen:
            _fail(f"{where}: {ctype.name} kaydında yinelenen alan: {item[0]}")
        seen.add(item[0])
        if item[1].kind not in _FIELD_KINDS:
            _fail(f"{where}: {ctype.name}.{item[0]} alanının türü kayıt alanı olamaz.")
        _check_type(item[1], f"{where} {ctype.name}.{item[0]}")


def _field_type(container: CANType, operand, where: str) -> CANType:
    """The type of the field a record_get / record_set operand names."""
    if container.kind is not TypeKind.STRUCT:
        _fail(f"{where}: alan erişimi yalnızca kayıt üzerinde.")
    if not isinstance(operand, Literal) or operand.type != _TEXT or not isinstance(operand.value, str):
        _fail(f"{where}: alan adı bir metin sabiti olmalı.")
    for name, ftype in container.fields:
        if name == operand.value:
            return ftype
    _fail(f"{where}: {container.name} kaydında '{operand.value}' alanı yok.")


def _check_function_type(ctype: CANType, where: str) -> None:
    sig = ctype.signature
    if not (isinstance(sig, tuple) and len(sig) == 2 and isinstance(sig[0], tuple)
            and isinstance(sig[1], CANType)):
        _fail(f"{where}: işlev türünün imzası eksik ya da bozuk.")
    for index, ptype in enumerate(sig[0]):
        if ptype.kind is TypeKind.VOID:
            _fail(f"{where}: işlev parametresi void olamaz.")
        _check_type(ptype, f"{where} parametre {index + 1}")
    _check_type(sig[1], f"{where} dönüş")


def _check_literal(literal: Literal, where: str) -> None:
    _check_type(literal.type, where)
    kind, value = literal.type.kind, literal.value
    if kind is TypeKind.BOOL:
        if not isinstance(value, bool):
            _fail(f"{where}: bool türünde değer bekleniyor.")
    elif kind is TypeKind.INT:
        if not isinstance(value, int) or isinstance(value, bool):
            _fail(f"{where}: tam sayı değeri bekleniyor.")
        bits = literal.type.bits
        if literal.type.signed:
            low, high = -(1 << (bits - 1)), (1 << (bits - 1)) - 1
        else:
            low, high = 0, (1 << bits) - 1
        if not low <= value <= high:
            _fail(f"{where}: {value} değeri {bits} bit sınırına sığmıyor (taşma reddedildi).")
    elif kind is TypeKind.FLOAT:
        if not isinstance(value, float) or not math.isfinite(value):
            _fail(f"{where}: sonlu ondalık değer bekleniyor.")
    elif kind is TypeKind.STRING:
        if not isinstance(value, str):
            _fail(f"{where}: metin değeri bekleniyor.")
    elif kind is TypeKind.BYTE:
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 255:
            _fail(f"{where}: byte değeri 0..255 olmalı.")
    elif kind is TypeKind.FUNCTION:
        if not isinstance(value, str) or not value:
            _fail(f"{where}: işlev değeri bir fonksiyon adı olmalı.")
    else:
        _fail(f"{where}: {kind.value} türünde sabit desteklenmiyor.")


def _targets(ins: CANInstruction) -> list[BlockRef]:
    if ins.opcode == "branch":
        candidates = ins.operands[:1]
    elif ins.opcode == "conditional_branch":
        candidates = ins.operands[1:3]
    else:
        candidates = []
    return [op for op in candidates if isinstance(op, BlockRef)]


def _validate_function(function: CANFunction, module: CANModule,
                       functions: dict[str, CANFunction]) -> None:
    where_fn = f"fonksiyon {function.name}"
    if not isinstance(function.name, str) or not function.name:
        _fail("Fonksiyon adı boş olamaz.")
    _check_type(function.return_type, f"{where_fn} dönüş")

    env: dict[str, CANType] = {}
    for pname, ptype in function.parameters:
        if not isinstance(pname, str) or not pname:
            _fail(f"{where_fn}: parametre adı boş olamaz.")
        if pname in env:
            _fail(f"{where_fn}: yinelenen parametre {pname}")
        if ptype.kind is TypeKind.VOID:
            _fail(f"{where_fn}: void türünde parametre olamaz.")
        _check_type(ptype, f"{where_fn} parametre {pname}")
        env[pname] = ptype

    if not function.blocks:
        _fail(f"{where_fn}: en az bir blok gerekli.")
    block_names = {block.name for block in function.blocks}
    if len(block_names) != len(function.blocks):
        _fail(f"{where_fn}: yinelenen blok adı.")

    preds: dict[str, set[str]] = {name: set() for name in block_names}
    for block in function.blocks:
        if block.instructions and block.instructions[-1].opcode in TERMINATORS:
            for target in _targets(block.instructions[-1]):
                if target.name in preds:
                    preds[target.name].add(block.name)

    # 0.22.0: blocks are checked in reverse postorder, so a definition that dominates a
    # use is always seen first. Visibility is decided by dominance, not by list order.
    rpo, dom = _dominators(function, preds)
    defs = _definitions(function)
    by_name = {b.name: b for b in function.blocks}
    deferred: list[tuple[str, CANType, str, str]] = []
    for name in rpo:
        _validate_block(by_name[name], function, module, functions, env,
                        block_names, preds[name], deferred, dom, defs)

    for name, expected, where, pred in deferred:
        if name in env:
            actual = env[name]
        elif name in module.constants:
            actual = module.constants[name].type
        else:
            _fail(f"{where}: tanımsız değişken {name}")
        if actual != expected:
            _fail(f"{where}: phi girişi {name} türü phi türüyle uyuşmuyor")
        if name in defs and defs[name][0] != pred and defs[name][0] not in dom[pred]:
            _fail(f"{where}: phi girişi {name} öncül {pred} tarafından dominate edilmiyor")


def _dominators(function: CANFunction, preds: dict):
    """Reverse postorder of the reachable blocks, and each block's dominator set.
    An unreachable block is an error: nothing dominates it and it is never run."""
    entry = function.blocks[0].name
    succ: dict[str, list[str]] = {b.name: [] for b in function.blocks}
    for name, sources in preds.items():
        for source in sources:
            succ[source].append(name)
    seen: set[str] = set()
    postorder: list[str] = []

    def visit(name: str) -> None:
        seen.add(name)
        for nxt in succ[name]:
            if nxt not in seen:
                visit(nxt)
        postorder.append(name)

    visit(entry)
    for block in function.blocks:
        if block.name not in seen:
            _fail(f"fonksiyon {function.name}: erişilemeyen blok: {block.name}")
    rpo = list(reversed(postorder))
    dom = {name: set(seen) for name in rpo}
    dom[entry] = {entry}
    changed = True
    while changed:
        changed = False
        for name in rpo[1:]:
            sources = [p for p in preds[name] if p in dom]
            new = {name} | set.intersection(*(dom[p] for p in sources))
            if new != dom[name]:
                dom[name] = new
                changed = True
    return rpo, dom


def _definitions(function: CANFunction) -> dict:
    """value name -> (defining block, index inside it)"""
    defs: dict[str, tuple[str, int]] = {}
    for block in function.blocks:
        for index, ins in enumerate(block.instructions):
            if ins.result is not None and ins.result not in defs:
                defs[ins.result] = (block.name, index)
    return defs


def _check_visible(name: str, use_block: str, use_index: int, defs: dict, dom: dict, where: str) -> None:
    def_block, def_index = defs[name]
    if def_block == use_block:
        if def_index >= use_index:
            _fail(f"{where}: {name} kullanılmadan önce tanımlanıyor (aynı blokta sonra).")
    elif def_block not in dom[use_block]:
        _fail(f"{where}: {name} tanımı {use_block} bloğunu dominate etmiyor (tanım {def_block} bloğunda).")


def _validate_block(block: CANBasicBlock, function: CANFunction, module: CANModule,
                    functions: dict[str, CANFunction], env: dict[str, CANType],
                    block_names: set[str], preds: set[str],
                    deferred: list, dom: dict, defs: dict) -> None:
    where = f"{function.name}/{block.name}"
    if not block.instructions:
        _fail(f"{where}: blok boş; terminator eksik.")
    last = len(block.instructions) - 1
    seen_body = False
    for index, instruction in enumerate(block.instructions):
        if instruction.opcode in TERMINATORS and index != last:
            _fail(f"{where}: terminator blok ortasında.")
        if index == last and instruction.opcode not in TERMINATORS:
            _fail(f"{where}: blok bir terminator ile bitmiyor.")
        if instruction.opcode == "phi":
            if seen_body:
                _fail(f"{where}: phi komutları blok başında olmalı.")
            if block is function.blocks[0]:
                _fail(f"{where}: giriş bloğunda phi olamaz.")
        else:
            seen_body = True
        _validate_instruction(instruction, function, module, functions, env,
                              block_names, preds, deferred, where,
                              block.name, index, dom, defs)


def _operand_type(operand, env: dict[str, CANType], module: CANModule, where: str) -> CANType:
    if isinstance(operand, VarRef):
        if operand.name in env:
            return env[operand.name]
        if operand.name in module.constants:
            return module.constants[operand.name].type
        _fail(f"{where}: tanımsız değişken {operand.name}")
    if isinstance(operand, Literal):
        _check_literal(operand, where)
        return operand.type
    _fail(f"{where}: değer olarak kullanılamayan operand: {type(operand).__name__}")


def _validate_instruction(ins: CANInstruction, function: CANFunction, module: CANModule,
                          functions: dict[str, CANFunction], env: dict[str, CANType],
                          block_names: set[str], preds: set[str], deferred: list,
                          where: str, use_block: str = "", use_index: int = 0,
                          dom: dict | None = None, defs: dict | None = None) -> None:
    if not isinstance(ins, CANInstruction):
        _fail(f"{where}: geçersiz komut.")
    op, ops = ins.opcode, ins.operands
    if op not in ALLOWED_OPCODES:
        _fail(f"{where}: geçersiz opcode: {op}")
    where = f"{where} ({op})"

    def need(count: int) -> None:
        if len(ops) != count:
            _fail(f"{where}: {count} operand bekleniyor, {len(ops)} verildi.")

    def value_type(index: int) -> CANType:
        operand = ops[index]
        if isinstance(operand, VarRef) and defs and operand.name in defs:
            _check_visible(operand.name, use_block, use_index, defs, dom, where)
        return _operand_type(operand, env, module, where)

    def produce(ctype: CANType) -> None:
        if ins.result is None:
            _fail(f"{where}: sonuç adı bekleniyor.")
        if not isinstance(ins.result, str) or not ins.result:
            _fail(f"{where}: sonuç adı geçersiz.")
        if ins.result in env or ins.result in module.constants:
            _fail(f"{where}: {ins.result} daha önce tanımlanmış (SSA ihlali).")
        env[ins.result] = ctype

    def no_result() -> None:
        if ins.result is not None:
            _fail(f"{where}: bu komut sonuç üretmez.")

    if op == "const":
        need(1)
        if not isinstance(ops[0], Literal):
            _fail(f"{where}: const bir Literal bekler.")
        _check_literal(ops[0], where)
        produce(ops[0].type)

    elif op == "phi":
        if not ops or not isinstance(ops[0], TypeOperand):
            _fail(f"{where}: phi ilk operand olarak TypeOperand almalı.")
        ptype = ops[0].type
        _check_type(ptype, where)
        if ptype.kind is TypeKind.VOID:
            _fail(f"{where}: void türünde phi olamaz.")
        pairs = ops[1:]
        if not pairs or len(pairs) % 2:
            _fail(f"{where}: phi (değer, blok) çiftleri bekler.")
        incoming: list[str] = []
        for i in range(0, len(pairs), 2):
            value, pred = pairs[i], pairs[i + 1]
            if not isinstance(value, VarRef):
                _fail(f"{where}: phi değeri VarRef olmalı.")
            if not isinstance(pred, BlockRef):
                _fail(f"{where}: phi öncül bloğu BlockRef olmalı.")
            incoming.append(pred.name)
            deferred.append((value.name, ptype, where, pred.name))
        if len(incoming) != len(set(incoming)):
            _fail(f"{where}: yinelenen phi girişi.")
        if set(incoming) != preds:
            _fail(f"{where}: phi girişleri bloğun öncülleriyle birebir uyuşmuyor.")
        produce(ptype)

    elif op in _ARITH or op in ("mod", "floordiv"):
        need(2)
        a, b = value_type(0), value_type(1)
        if a != b:
            _fail(f"{where}: operand türleri uyuşmuyor ({a.kind.value}, {b.kind.value}).")
        if op in ("mod", "floordiv"):
            if a.kind is not TypeKind.INT:
                _fail(f"{where}: {op} yalnızca tam sayı üzerinde tanımlı.")
        elif op == "add" and a.kind is TypeKind.STRING:
            pass  # text concatenation
        elif a.kind not in _NUMERIC:
            _fail(f"{where}: aritmetik yalnızca sayılar üzerinde tanımlı.")
        if op in ("div", "mod", "floordiv") and isinstance(ops[1], Literal) and ops[1].value == 0:
            _fail(f"{where}: sabit sıfıra bölme.")
        produce(a)

    elif op in _EQUALITY:
        need(2)
        if value_type(0) != value_type(1):
            _fail(f"{where}: karşılaştırılan türler uyuşmuyor.")
        produce(_BOOL)

    elif op in _ORDER:
        need(2)
        a, b = value_type(0), value_type(1)
        if a != b or a.kind not in _NUMERIC | {TypeKind.STRING}:
            _fail(f"{where}: sıralama yalnızca aynı sayısal veya metin türünde tanımlı.")
        produce(_BOOL)

    elif op in _LOGIC:
        need(2)
        if value_type(0) != _BOOL or value_type(1) != _BOOL:
            _fail(f"{where}: mantıksal işlem bool bekler.")
        produce(_BOOL)

    elif op == "not":
        need(1)
        if value_type(0) != _BOOL:
            _fail(f"{where}: not bool bekler.")
        produce(_BOOL)

    elif op == "call":
        if not ops or not isinstance(ops[0], FuncRef):
            _fail(f"{where}: ilk operand çağrılacak fonksiyon olmalı.")
        callee = functions.get(ops[0].name)
        if callee is None:
            _fail(f"{where}: tanımsız fonksiyon {ops[0].name}")
        args = ops[1:]
        if len(args) != len(callee.parameters):
            _fail(f"{where}: {callee.name} {len(callee.parameters)} argüman bekliyor.")
        for index, (pname, ptype) in enumerate(callee.parameters):
            if value_type(index + 1) != ptype:
                _fail(f"{where}: {pname} argümanının türü uyuşmuyor.")
        if callee.return_type.kind is TypeKind.VOID:
            no_result()
        else:
            produce(callee.return_type)

    elif op in ("result_ok", "result_err"):
        need(2)
        if not isinstance(ops[0], TypeOperand):
            _fail(f"{where}: {op} ilk operand olarak TypeOperand almalı.")
        rtype = ops[0].type
        _check_type(rtype, where)
        if rtype.kind is not TypeKind.RESULT:
            _fail(f"{where}: {op} bir sonuç türü ister.")
        expected = rtype.element if op == "result_ok" else _TEXT
        if value_type(1) != expected:
            _fail(f"{where}: {op} değerinin türü uyuşmuyor.")
        produce(rtype)

    elif op in ("result_is_ok", "result_value", "result_error"):
        need(1)
        rtype = value_type(0)
        if rtype.kind is not TypeKind.RESULT:
            _fail(f"{where}: {op} yalnızca sonuç üzerinde.")
        produce({"result_is_ok": _BOOL, "result_value": rtype.element, "result_error": _TEXT}[op])

    elif op == "int_cast":
        need(2)
        if not isinstance(ops[0], TypeOperand):
            _fail(f"{where}: int_cast ilk operand olarak TypeOperand almalı.")
        target = ops[0].type
        _check_type(target, where)
        if target.kind is not TypeKind.INT or value_type(1).kind is not TypeKind.INT:
            _fail(f"{where}: int_cast tam sayı türleri arasında olmalı.")
        produce(target)

    elif op in BIT_OPS:
        need(BIT_OPS[op] + 1)
        if not isinstance(ops[0], TypeOperand):
            _fail(f"{where}: {op} ilk operand olarak TypeOperand almalı.")
        btype = ops[0].type
        _check_type(btype, where)
        if btype.kind is not TypeKind.INT or value_type(1) != btype:
            _fail(f"{where}: {op} ilk değeri belirtilen tam sayı türünde olmalı.")
        if BIT_OPS[op] == 2:
            expected = _INT if op in ("bit_shl", "bit_shr") else btype
            if value_type(2) != expected:
                _fail(f"{where}: {op} ikinci değerinin türü uyuşmuyor.")
        produce(btype)

    elif op in ("try_int", "try_float"):
        need(1)
        if value_type(0) != _TEXT:
            _fail(f"{where}: {op} yalnızca metin üzerinde.")
        produce(CANType(TypeKind.RESULT, element=_INT if op == "try_int" else _FLOAT))

    elif op == "record_make":
        if not ops or not isinstance(ops[0], TypeOperand):
            _fail(f"{where}: record_make ilk operand olarak TypeOperand almalı.")
        rtype = ops[0].type
        _check_type(rtype, where)
        if rtype.kind is not TypeKind.STRUCT:
            _fail(f"{where}: record_make bir kayıt türü ister.")
        if len(ops) - 1 != len(rtype.fields):
            _fail(f"{where}: {rtype.name} {len(rtype.fields)} alan bekliyor.")
        for index, (fname, ftype) in enumerate(rtype.fields):
            if value_type(index + 1) != ftype:
                _fail(f"{where}: {rtype.name}.{fname} alanının türü uyuşmuyor.")
        produce(rtype)

    elif op == "record_get":
        need(2)
        produce(_field_type(value_type(0), ops[1], where))

    elif op == "record_set":
        need(3)
        container = value_type(0)
        if value_type(2) != _field_type(container, ops[1], where):
            _fail(f"{where}: atanan değer alan türüyle uyuşmuyor.")
        produce(container)

    elif op == "map_make":
        if not ops or not isinstance(ops[0], TypeOperand):
            _fail(f"{where}: map_make ilk operand olarak TypeOperand almalı.")
        mtype = ops[0].type
        _check_type(mtype, where)
        if mtype.kind is not TypeKind.MAP:
            _fail(f"{where}: map_make bir sözlük türü ister.")
        if (len(ops) - 1) % 2:
            _fail(f"{where}: map_make anahtar ve değer çiftleri ister.")
        for index in range(1, len(ops), 2):
            if value_type(index) != mtype.key or value_type(index + 1) != mtype.element:
                _fail(f"{where}: sözlük girişinin türü sözlük türüyle uyuşmuyor.")
        produce(mtype)

    elif op in ("map_get", "map_set", "map_has", "map_remove"):
        need({"map_get": 2, "map_set": 3, "map_has": 2, "map_remove": 2}[op])
        mtype = value_type(0)
        if mtype.kind is not TypeKind.MAP:
            _fail(f"{where}: {op} yalnızca sözlük üzerinde.")
        if value_type(1) != mtype.key:
            _fail(f"{where}: anahtar türü sözlüğün anahtar türüyle uyuşmuyor.")
        if op == "map_set" and value_type(2) != mtype.element:
            _fail(f"{where}: atanan değer sözlüğün değer türüyle uyuşmuyor.")
        produce({"map_get": mtype.element, "map_set": mtype, "map_has": _BOOL, "map_remove": mtype}[op])

    elif op in ("map_keys", "map_values"):
        need(1)
        mtype = value_type(0)
        if mtype.kind is not TypeKind.MAP:
            _fail(f"{where}: {op} yalnızca sözlük üzerinde.")
        produce(CANType(TypeKind.ARRAY, element=mtype.key if op == "map_keys" else mtype.element))

    elif op == "list_make":
        if not ops:
            _fail(f"{where}: boş liste literali tür bilgisi olmadan çıkarılamaz.")
        element = value_type(0)
        if element.kind not in _LIST_ELEMENT_KINDS:
            _fail(f"{where}: liste elemanı türü desteklenmiyor.")
        for index in range(1, len(ops)):
            if value_type(index) != element:
                _fail(f"{where}: liste elemanlarının türleri aynı olmalı.")
        produce(CANType(TypeKind.ARRAY, element=element))

    elif op == "list_fill":
        need(2)
        if value_type(0) != _INT:
            _fail(f"{where}: eleman sayısı tam sayı olmalı.")
        produce(CANType(TypeKind.ARRAY, element=value_type(1)))

    elif op == "slice":
        need(4)
        ctype = ops[0].type if isinstance(ops[0], TypeOperand) else None
        if ctype is None or ctype.kind not in (TypeKind.ARRAY, TypeKind.STRING) or value_type(1) != ctype:
            _fail(f"{where}: dilimleme yalnızca liste ve metin üzerinde.")
        if value_type(2) != _INT or value_type(3) != _INT:
            _fail(f"{where}: dilim sınırları tam sayı olmalı.")
        produce(ctype)

    elif op == "list_append":
        need(2)
        container = value_type(0)
        if container.kind is not TypeKind.ARRAY or value_type(1) != container.element:
            _fail(f"{where}: ekle: liste ve aynı türde bir değer gerekir.")
        produce(container)

    elif op == "list_get":
        need(2)
        container = value_type(0)
        if container.kind not in (TypeKind.ARRAY, TypeKind.STRING):
            _fail(f"{where}: indeksleme yalnızca liste ve metin üzerinde.")
        if value_type(1) != _INT:
            _fail(f"{where}: indeks tam sayı olmalı.")
        produce(container.element if container.kind is TypeKind.ARRAY else _TEXT)

    elif op in _CONVERT_TO:
        need(1)
        if value_type(0).kind not in _CONVERT_FROM[op]:
            _fail(f"{where}: bu dönüşüm bu türde desteklenmiyor.")
        produce(_CONVERT_TO[op])

    elif op == "list_set":
        need(3)
        container = value_type(0)
        if container.kind is not TypeKind.ARRAY:
            _fail(f"{where}: indeks ataması yalnızca liste üzerinde.")
        if value_type(1) != _INT:
            _fail(f"{where}: liste indeksi tam sayı olmalı.")
        if value_type(2) != container.element:
            _fail(f"{where}: atanan değer liste elemanı türüyle uyuşmuyor.")
        produce(container)

    elif op == "len":
        need(1)
        if value_type(0).kind not in (TypeKind.ARRAY, TypeKind.STRING, TypeKind.MAP):
            _fail(f"{where}: uzunluk yalnızca liste, metin ve sözlük üzerinde.")
        produce(_INT)

    elif op in ("text_starts", "text_ends"):
        if len(ops) != 2:
            _fail(f"{where}: başlar/biter iki argüman ister.")
        if value_type(0) != CANType(TypeKind.STRING) or value_type(1) != CANType(TypeKind.STRING):
            _fail(f"{where}: başlar/biter yalnızca metin üzerinde.")
        produce(CANType(TypeKind.BOOL))

    elif op == "text_contains":
        if len(ops) != 2:
            _fail(f"{where}: içerir iki argüman ister.")
        if value_type(0) != CANType(TypeKind.STRING) or value_type(1) != CANType(TypeKind.STRING):
            _fail(f"{where}: içerir yalnızca metin üzerinde.")
        produce(CANType(TypeKind.BOOL))

    elif op == "make_closure":
        # operands: the name of a lifted function, then the captured values in front of its parameters
        if not ops or not isinstance(ops[0], Literal) or not isinstance(ops[0].value, str):
            _fail(f"{where}: make_closure önce bir fonksiyon adı almalı.")
        target = functions.get(ops[0].value)
        if target is None:
            _fail(f"{where}: tanımsız fonksiyon: {ops[0].value}")
        count = ins.metadata.get("captures")
        if not isinstance(count, int) or isinstance(count, bool) or not 0 <= count <= len(target.parameters):
            _fail(f"{where}: yakalanan değer sayısı geçersiz.")
        captured = ops[1:]
        if len(captured) != count:
            _fail(f"{where}: {count} yakalanan değer bekleniyor.")
        for index, (_, ptype) in enumerate(target.parameters[:count]):
            if value_type(index + 1) != ptype:
                _fail(f"{where}: yakalanan değerin türü uyuşmuyor.")
        rest = tuple(p for _, p in target.parameters[count:])
        produce(CANType(TypeKind.FUNCTION, signature=(rest, target.return_type)))

    elif op == "call_value":
        if not ops:
            _fail(f"{where}: çağrılacak işlev değeri eksik.")
        ftype = value_type(0)
        if ftype.kind is not TypeKind.FUNCTION:
            _fail(f"{where}: yalnızca işlev değeri çağrılabilir.")
        params, ret = ftype.signature
        args = ops[1:]
        if len(args) != len(params):
            _fail(f"{where}: işlev {len(params)} argüman bekliyor.")
        for index, ptype in enumerate(params):
            if value_type(index + 1) != ptype:
                _fail(f"{where}: işlev argümanının türü uyuşmuyor.")
        if ret.kind is TypeKind.VOID:
            no_result()
        else:
            produce(ret)

    elif op == "syscall":
        if not ops or not isinstance(ops[0], SysRef):
            _fail(f"{where}: ilk operand sistem çağrısı adı olmalı.")
        spec = SYSCALLS.get(ops[0].name)
        if spec is None:
            _fail(f"{where}: bilinmeyen sistem çağrısı: {ops[0].name}")
        args = ops[1:]
        if len(args) not in spec.arities:
            _fail(f"{where}: {spec.name} {sorted(spec.arities)} argüman bekliyor.")
        for index in range(len(args)):
            if value_type(index + 1).kind not in spec.args[index]:
                _fail(f"{where}: {spec.name} argüman türü desteklenmiyor.")
        if spec.capability is not None and spec.capability not in module.capabilities:
            _fail(f"{where}: {spec.name} için '{spec.capability}' yeteneği bildirilmemiş.")
        if spec.result is None:
            no_result()
        else:
            produce(spec.result)

    elif op == "branch":
        need(1)
        _check_target(ops[0], block_names, where)
        no_result()

    elif op == "conditional_branch":
        need(3)
        if value_type(0) != _BOOL:
            _fail(f"{where}: koşul bool olmalı.")
        _check_target(ops[1], block_names, where)
        _check_target(ops[2], block_names, where)
        no_result()

    elif op == "return":
        no_result()
        if function.return_type.kind is TypeKind.VOID:
            need(0)
        else:
            need(1)
            if value_type(0) != function.return_type:
                _fail(f"{where}: dönüş türü fonksiyon türüyle uyuşmuyor.")


def _check_target(operand, block_names: set[str], where: str) -> None:
    if not isinstance(operand, BlockRef):
        _fail(f"{where}: dal hedefi BlockRef olmalı.")
    if operand.name not in block_names:
        _fail(f"{where}: geçersiz dal hedefi {operand.name}")
