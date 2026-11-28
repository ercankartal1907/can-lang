# CAN 0.67.0 test results

Command: `python -m unittest discover -s tests -v`
Environment: Windows (local, Python 3.15, legacy code page cp1254 with warnings as errors): all tests pass. CI: Ubuntu and Windows, Python 3.10 and 3.12, passed for 0.66.0 (commit 3f538fa) and for the bill-splitter commit (7a76e70).

Result: **381 run, 381 passed, 0 failed, 1 skipped (symlink, needs privileges on Windows)**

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
| test_console_input | 5 |
| test_decimal_input | 4 |
| test_decision_examples | 3 |
| test_decisions_present | 2 |
| test_docs_examples | 2 |
| test_dominance | 6 |
| test_engine | 8 |
| test_example_apps | 1 |
| test_filesystem | 14 |
| test_for_each | 9 |
| test_fs_syscalls | 12 |
| test_function_values | 9 |
| test_fuzz | 4 |
| test_imports | 10 |
| test_infer | 10 |
| test_integer_input | 4 |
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
| test_prompt | 4 |
| test_rules | 4 |
| test_runtime | 22 |
| test_statement_lines | 3 |
| test_structure | 2 |
| test_syscall | 8 |
| test_text | 9 |
| test_text_case | 3 |
| test_text_indexing | 5 |
| test_toplevel | 9 |
| test_tutorial | 1 |
| test_tutorial_errors | 1 |
| test_tutorial_input | 1 |
| test_typecheck | 8 |
| test_typing_parity | 6 |

Windows SyntaxWarning (`"\." is an invalid escape sequence`): not reproduced in the current tree under cp1254 with `-W error::SyntaxWarning`; monitored.

Not tested: CAN Studio GUI, native binaries (not implemented).
