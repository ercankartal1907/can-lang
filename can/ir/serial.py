"""CAN IR serialization: a JSON schema plus the migration registry hook.

Format:
{
  "format": "can-ir", "ir_version": 1, "name": ..., "capabilities": [...],
  "constants": {name: literal}, "functions": [ {name, parameters, return_type,
  blocks: [ {name, instructions: [ {opcode, operands, result, metadata} ]} ],
  metadata} ], "metadata": {...}
}
Operands: {"op": "var"|"fn"|"block", "name": ...},
          {"op": "lit", "type": ctype, "value": ...} or {"op": "type", "type": ctype}
"""
from __future__ import annotations

import json
from typing import Any

from .core import (
    CAN_IR_FORMAT, CAN_IR_VERSION, BlockRef, CANBasicBlock, CANFunction,
    CANInstruction, CANModule, CANType, FuncRef, IRValidationError, Literal, SysRef,
    TypeKind, TypeOperand, VarRef, SysRef,
)
from .validate import validate_module


def _type_to(ctype: CANType) -> dict[str, Any]:
    out = {"kind": ctype.kind.value, "name": ctype.name,
           "bits": ctype.bits, "signed": ctype.signed}
    if ctype.element is not None:
        out["element"] = _type_to(ctype.element)
    if ctype.key is not None:
        out["key"] = _type_to(ctype.key)
    if ctype.signature is not None:
        params, ret = ctype.signature
        out["signature"] = {"params": [_type_to(p) for p in params], "ret": _type_to(ret)}
    if ctype.fields:
        out["fields"] = [{"name": n, "type": _type_to(t)} for n, t in ctype.fields]
    return out


def _operand_to(operand) -> dict[str, Any]:
    if isinstance(operand, VarRef):
        return {"op": "var", "name": operand.name}
    if isinstance(operand, FuncRef):
        return {"op": "fn", "name": operand.name}
    if isinstance(operand, SysRef):
        return {"op": "sys", "name": operand.name}
    if isinstance(operand, BlockRef):
        return {"op": "block", "name": operand.name}
    if isinstance(operand, Literal):
        return {"op": "lit", "type": _type_to(operand.type), "value": operand.value}
    if isinstance(operand, TypeOperand):
        return {"op": "type", "type": _type_to(operand.type)}
    raise IRValidationError(f"Serileştirilemeyen operand: {type(operand).__name__}")


def to_dict(module: CANModule) -> dict[str, Any]:
    return {
        "format": CAN_IR_FORMAT,
        "ir_version": module.ir_version,
        "name": module.name,
        "capabilities": sorted(module.capabilities),
        "constants": {n: {"type": _type_to(l.type), "value": l.value}
                      for n, l in module.constants.items()},
        "functions": [
            {
                "name": fn.name,
                "parameters": [{"name": n, "type": _type_to(t)} for n, t in fn.parameters],
                "return_type": _type_to(fn.return_type),
                "blocks": [
                    {"name": b.name,
                     "instructions": [
                         {"opcode": i.opcode,
                          "operands": [_operand_to(o) for o in i.operands],
                          "result": i.result,
                          "metadata": i.metadata}
                         for i in b.instructions]}
                    for b in fn.blocks],
                "metadata": fn.metadata,
            }
            for fn in module.functions
        ],
        "metadata": module.metadata,
    }


def _req(data: Any, key: str, types: type | tuple, where: str) -> Any:
    if not isinstance(data, dict) or key not in data:
        raise IRValidationError(f"{where}: '{key}' alanı eksik.")
    value = data[key]
    if not isinstance(value, types):
        raise IRValidationError(f"{where}: '{key}' alanı yanlış türde.")
    # bool is a subclass of int in Python; an integer field must not accept true/false.
    if types is int and isinstance(value, bool):
        raise IRValidationError(f"{where}: '{key}' tam sayı olmalı, bool verildi.")
    return value


def _type_from(data: Any, where: str) -> CANType:
    kind_raw = _req(data, "kind", str, where)
    try:
        kind = TypeKind(kind_raw)
    except ValueError as exc:
        raise IRValidationError(f"{where}: bilinmeyen tür {kind_raw!r}") from exc
    element = None
    if data.get("element") is not None:
        element = _type_from(_req(data, "element", dict, where), where)
    signature = None
    if data.get("signature") is not None:
        sig = _req(data, "signature", dict, where)
        signature = (tuple(_type_from(p, where) for p in _req(sig, "params", list, where)),
                     _type_from(_req(sig, "ret", dict, where), where))
    key = _type_from(_req(data, "key", dict, where), where) if data.get("key") is not None else None
    fields = ()
    if data.get("fields") is not None:
        items = _req(data, "fields", list, where)
        fields = tuple((_req(item, "name", str, where), _type_from(_req(item, "type", dict, where), where))
                       for item in items)
    return CANType(kind=kind,
                   fields=fields,
                   name=_req(data, "name", str, where),
                   bits=_req(data, "bits", int, where),
                   signed=_req(data, "signed", bool, where),
                   element=element, signature=signature, key=key)


def _operand_from(data: Any, where: str):
    op = _req(data, "op", str, where)
    if op == "var":
        return VarRef(_req(data, "name", str, where))
    if op == "fn":
        return FuncRef(_req(data, "name", str, where))
    if op == "sys":
        return SysRef(_req(data, "name", str, where))
    if op == "block":
        return BlockRef(_req(data, "name", str, where))
    if op == "lit":
        return Literal(_type_from(_req(data, "type", dict, where), where),
                       _req(data, "value", object, where))
    if op == "type":
        return TypeOperand(_type_from(_req(data, "type", dict, where), where))
    raise IRValidationError(f"{where}: bilinmeyen operand türü {op!r}")


def _migrate(data: Any) -> dict[str, Any]:
    """Migration registry. Only IR version 1 exists, so there are no steps yet.
    Add `if version == N: data = upgrade_N_to_N+1(data)` here when v2 lands."""
    version = _req(data, "ir_version", int, "modül")
    if version == CAN_IR_VERSION:
        return data
    raise IRValidationError(
        f"Desteklenmeyen IR sürümü {version}; bu sürüm için migration kaydı yok."
    )


def from_dict(data: Any) -> CANModule:
    if not isinstance(data, dict):
        raise IRValidationError("IR belgesi bir nesne olmalı.")
    if data.get("format") != CAN_IR_FORMAT:
        raise IRValidationError("IR biçimi can-ir değil.")
    data = _migrate(data)
    where = "modül"
    module = CANModule(
        name=_req(data, "name", str, where),
        ir_version=CAN_IR_VERSION,
        capabilities=frozenset(_req(data, "capabilities", list, where)),
        metadata=_req(data, "metadata", dict, where),
    )
    for cname, centry in _req(data, "constants", dict, where).items():
        module.constants[cname] = Literal(
            _type_from(_req(centry, "type", dict, cname), cname),
            _req(centry, "value", object, cname))
    for fdata in _req(data, "functions", list, where):
        fwhere = f"fonksiyon {fdata.get('name', '?') if isinstance(fdata, dict) else '?'}"
        params = [(_req(p, "name", str, fwhere), _type_from(_req(p, "type", dict, fwhere), fwhere))
                  for p in _req(fdata, "parameters", list, fwhere)]
        fn = CANFunction(
            name=_req(fdata, "name", str, fwhere),
            parameters=params,
            return_type=_type_from(_req(fdata, "return_type", dict, fwhere), fwhere),
            metadata=_req(fdata, "metadata", dict, fwhere),
        )
        for bdata in _req(fdata, "blocks", list, fwhere):
            bwhere = f"{fn.name}/{_req(bdata, 'name', str, fwhere)}"
            block = CANBasicBlock(name=bdata["name"])
            for idata in _req(bdata, "instructions", list, bwhere):
                block.instructions.append(CANInstruction(
                    opcode=_req(idata, "opcode", str, bwhere),
                    operands=[_operand_from(o, bwhere) for o in _req(idata, "operands", list, bwhere)],
                    result=idata.get("result"),
                    metadata=_req(idata, "metadata", dict, bwhere),
                ))
            fn.blocks.append(block)
        module.functions.append(fn)
    return module


def dumps(module: CANModule) -> str:
    validate_module(module)
    return json.dumps(to_dict(module), ensure_ascii=False, allow_nan=False,
                      indent=2, sort_keys=True)


def _reject_constant(token: str) -> None:
    raise IRValidationError(f"JSON içinde {token} yasak.")


def loads(text: str) -> CANModule:
    try:
        data = json.loads(text, parse_constant=_reject_constant)
    except json.JSONDecodeError as exc:
        raise IRValidationError(f"IR JSON hatalı: {exc}") from exc
    module = from_dict(data)
    validate_module(module)
    return module
