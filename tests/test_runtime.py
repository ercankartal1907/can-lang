import unittest
from can.errors import CANError
from can.runtime import Interpreter
from can.security import SecurityPolicy, SecurityError, validate_capability_manifest

class RuntimeTests(unittest.TestCase):
    def run_code(self, code):
        out = []
        Interpreter(output=out.append).run(code)
        return out
    def test_turkish(self):
        self.assertEqual(self.run_code('değişken x = 4\nyazdır(x * 2)'), ['8'])
    def test_english(self):
        self.assertEqual(self.run_code('let x = 4\nprint(x * 2)'), ['8'])
    def test_function(self):
        self.assertEqual(self.run_code('fn add(a,b)\n return a+b\nend\nprint(add(2,3))'), ['5'])
    def test_loop(self):
        self.assertEqual(self.run_code('let x=1\nwhile x<4\n print(x)\n x=x+1\nend'), ['1','2','3'])
    def test_if(self):
        self.assertEqual(self.run_code('if true\n print("yes")\nelse\n print("no")\nend'), ['yes'])
    def test_if_without_else(self):
        self.assertEqual(self.run_code('let x = 3\nif x > 1\n print("big")\nend\nprint("after")'), ['big', 'after'])
    def test_typed_function_checks_params_and_return(self):
        self.assertEqual(self.run_code('fn f(a: tam): tam\n return a + 1\nend\nprint(f(4))'), ['5'])
        with self.assertRaises(CANError): self.run_code('fn f(a: tam): tam\n return a\nend\nprint(f(1.5))')
        with self.assertRaises(CANError): self.run_code('fn f(a: tam): tam\n a = a\nend\nprint(f(1))')
    def test_undefined(self):
        with self.assertRaises(CANError): self.run_code('print(missing)')
    def test_typed_variable(self):
        self.assertEqual(self.run_code('değişken yaş: tam = 25\nyazdır(yaş)'), ['25'])
    def test_typed_variable_rejects_wrong_type(self):
        with self.assertRaises(CANError): self.run_code('let age: int = "twenty"')
    def test_list_and_index(self):
        self.assertEqual(self.run_code('let numbers = [10, 20, 30]\nprint(numbers[1])'), ['20'])
    def test_builtin_length(self):
        self.assertEqual(self.run_code('let names = ["Ada", "Alan"]\nprint(len(names))'), ['2'])
    def test_type_builtin(self):
        self.assertEqual(self.run_code('print(type_of(12))'), ['int'])
    def test_shield_rejects_oversized_text_before_allocation(self):
        vm = Interpreter(policy=SecurityPolicy(max_string_chars=20))
        with self.assertRaises(CANError):
            vm.run('let x = "abc" * 100')
    def test_shield_limits_call_depth(self):
        vm = Interpreter(policy=SecurityPolicy(max_call_depth=5))
        code = 'fn recurse()\n return recurse()\nend\nlet x = recurse()'
        with self.assertRaisesRegex(CANError, 'çağrı derinliği'):
            vm.run(code)
    def test_shield_limits_source_size(self):
        vm = Interpreter(policy=SecurityPolicy(max_source_chars=10))
        with self.assertRaisesRegex(CANError, 'Kaynak kod boyutu'):
            vm.run('print("this is too long")')
    def test_capability_manifest_is_request_not_grant(self):
        requested = validate_capability_manifest({
            'format': 'can-capabilities-v1',
            'capabilities': ['network.connect']
        })
        self.assertIn('network.connect', requested)
        policy = SecurityPolicy()
        self.assertFalse(policy.allows('network.connect'))
        with self.assertRaises(SecurityError):
            policy.require('network.connect')
    def test_capability_manifest_rejects_unknown_permission(self):
        with self.assertRaises(SecurityError):
            validate_capability_manifest({'format': 'can-capabilities-v1', 'capabilities': ['root.access']})
    def test_shield_limits_output_expansion(self):
        vm = Interpreter(output=lambda value: None, policy=SecurityPolicy(max_output_chars=20))
        with self.assertRaisesRegex(CANError, 'çıktısı güvenlik sınırını'):
            vm.run('let x = ["a", "b", "c", "d", "e"]\nprint(x)')
    def test_shield_rejects_non_finite_float(self):
        vm = Interpreter()
        with self.assertRaisesRegex(CANError, 'Sonlu olmayan'):
            vm.run('let x = 1e999')
    def test_shield_limits_instruction_budget(self):
        vm = Interpreter(output=lambda value: None, policy=SecurityPolicy(max_steps=8))
        with self.assertRaisesRegex(CANError, 'İşlem bütçesi'):
            vm.run('while true\n print(1)\nend')
    def test_shield_limits_parser_nesting(self):
        vm = Interpreter(policy=SecurityPolicy(max_parse_depth=8))
        with self.assertRaisesRegex(CANError, 'derinliği güvenlik sınırını'):
            vm.run('print((((((((((1))))))))))')
if __name__ == "__main__": unittest.main()
