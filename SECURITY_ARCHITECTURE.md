# CAN Shield — Security and Future OS Compatibility

## Security baseline

- **Default deny:** a new CAN project requests no operating-system capabilities.
- **Capabilities:** `filesystem.read`, `filesystem.write`, `filesystem.list`, `network.connect`, `process.spawn`, `device.camera`, `device.microphone`, `device.location`, `device.notifications`, `device.bluetooth`.
- **Manifest is not consent:** `can.permissions.json` declares requested permissions; it never grants them automatically.
- **Resource budgets:** source length, token count, parse nesting, execution steps, function-call depth, integer size, string size, list size and output size are bounded.
- **Value boundary:** only null, booleans, integers, finite floats, strings and lists of those values can enter the language runtime.

## Filesystem adapter in 0.1.0

The prototype exposes UTF-8 text-only operations behind explicit grants:

| CAN built-in | Capability | Behavior |
|---|---|---|
| `dosya_oku` / `read_text` | `filesystem.read` | Bounded UTF-8 text read |
| `dosya_yaz` / `write_text` | `filesystem.write` | Bounded UTF-8 text write |
| `dizin_listele` / `list_directory` | `filesystem.list` | Lists names, not host absolute paths |

All names are relative to a configured sandbox root. Absolute/drive paths, `..` traversal and detected symbolic links are rejected. The adapter does not create directories implicitly and does not expose delete, rename, shell, process, network or raw-device operations.

This is a host-runtime guard, not a secure OS boundary. A local concurrent attacker may still exploit filesystem race conditions on platforms where the host API cannot guarantee descriptor-relative traversal. The Python interpreter itself and the host OS remain in the trusted computing base. Do not run hostile code without OS-level process isolation.

## Architecture contract for the future CAN OS

1. **Stable ABI:** applications call versioned CAN system interfaces, never undocumented kernel internals.
2. **Typed IR:** source is parsed and type-checked into a versioned CAN IR; a verifier rejects malformed or unsafe modules before execution.
3. **Capability broker:** every privileged operation passes through a single permission broker; no ambient administrator/root access for ordinary apps.
4. **Process isolation:** each app has its own address space and least-privilege handles. Language checks never replace kernel isolation.
5. **Memory-safe core:** prefer memory-safe implementation languages for kernel and runtime; isolate unavoidable unsafe/native components.
6. **Driver model:** signed, versioned drivers and services are isolated in user space where practical; kernel-facing interfaces remain narrow.
7. **Signed software chain:** signed packages and updates, verified boot, rollback protection and signing-key revocation.
8. **Network boundaries:** outbound access is denied until granted; policies may restrict destinations, ports, certificates and data sharing.
9. **Audit and recovery:** grants, denials, app identity and updates are auditable; permissions can be revoked; recovery images are signed.
10. **Cross-platform mapping:** the same capability IDs map to native Windows/Linux/mobile permissions without silently widening access.
11. **Independent versioning:** language spec, IR, ABI, package format and capability manifest each have independent semantic versions.
12. **Privacy:** telemetry is off unless the user opts in; background activity is visible and revocable.

## Current limits

CAN 0.1.0 is a Python-hosted prototype. It is not a native compiler, bootable OS, antivirus, kernel sandbox, or production-grade filesystem isolation layer. The Windows/Linux support currently means the Python prototype can be developed and run on those hosts; native binary portability has not been implemented. Network APIs, hardware drivers, CAN IR, ABI implementation and OS kernel are still roadmap items. Before public release, the project needs fuzzing, cross-platform CI, independent security review, signed distribution and kernel-enforced isolation on its own OS.
