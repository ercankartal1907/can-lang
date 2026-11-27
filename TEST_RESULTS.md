# CAN 0.47.0 test results

Command: `python3 -m unittest discover -s tests -v`
Environment: Linux, Python 3.12.3. Windows was not tested in this environment.

Result: **354 run, 354 passed, 0 failed, 0 skipped**

| Module | Tests |
|---|---|
| test_acceptance | 5 |
| test_anonymous_functions | 9 |
| test_break_continue | 11 |
| test_builtin_rules | 3 |
| test_builtins | 7 |
| test_bytecode | 8 |
| test_bytecode_format | 16 |
| test_calls_on_results | 4 |
| test_cli_bytecode | 4 |
| test_closures | 8 |
| test_console_encoding | 1 |
| test_decision_examples | 3 |
| test_decisions_present | 2 |
| test_docs_examples | 2 |
| test_dominance | 6 |
| test_engine | 8 |
| test_filesystem | 14 |
| test_for_each | 9 |
| test_fs_syscalls | 12 |
| test_function_values | 9 |
| test_fuzz | 4 |
| test_imports | 10 |
| test_infer | 10 |
| test_ir | 29 |
| test_lazy_sandbox | 1 |
| test_list_mutation | 6 |
| test_list_params | 11 |
| test_lists | 14 |
| test_location | 9 |
| test_lower | 25 |
| test_migration | 9 |
| test_parity | 3 |
| test_project | 9 |
| test_rules | 4 |
| test_runtime | 22 |
| test_structure | 2 |
| test_syscall | 8 |
| test_text | 9 |
| test_text_indexing | 5 |
| test_toplevel | 9 |
| test_typecheck | 8 |
| test_typing_parity | 6 |

Mutant checked by hand: the parser refuses a call on a call result (the call-on-result tests fail).

Not tested: Windows itself (CI workflow not yet run on GitHub), CAN Studio GUI, native binaries (not implemented).
