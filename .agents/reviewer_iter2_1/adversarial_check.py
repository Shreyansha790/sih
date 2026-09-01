import sys
sys.path.insert(0, ".")
from sovereign_workbench.sandbox.ast_security import ASTSecurityInspector
from sovereign_workbench.sandbox.repair_loop import SinglePassRepairEngine, TracebackParser
from sovereign_workbench.sandbox.executor import SandboxExecutor

print("--- Starting Reviewer 1 Adversarial Verification ---")

# 1. asyncio.subprocess variations
p1 = [
    'import asyncio.subprocess',
    'from asyncio import subprocess',
    'from asyncio.subprocess import Process',
    'import asyncio.subprocess as asp',
    'from asyncio.subprocess import create_subprocess_exec',
    'import asyncio\nfrom asyncio import subprocess',
]
for c in p1:
    safe, viol = ASTSecurityInspector.inspect(c)
    assert not safe, f'FAILED to block asyncio.subprocess variant:\n{c}'
print('[PASS] Check 1 passed: asyncio.subprocess blocked across all direct, alias, and from-import variants.')

# 2. from os import system & dangerous OS calls
p2 = [
    'from os import system',
    'from os import system as mysys',
    'from os import popen',
    'from os import kill',
    'from os import unlink',
    'from os import remove',
    'from os import rmdir',
    'from os import fork',
    'import os as myos\nmyos.system("whoami")',
    'from os import system as s\ns("whoami")',
]
for c in p2:
    safe, viol = ASTSecurityInspector.inspect(c)
    assert not safe, f'FAILED to block OS exploit:\n{c}'
print('[PASS] Check 2 passed: OS destructive calls, aliasing, and direct symbol imports blocked.')

# 3. sys and builtins
p3 = [
    'import sys',
    'from sys import argv',
    'import sys as s',
    'import builtins',
    'from builtins import eval',
    'from builtins import exec',
    'import builtins as b',
    'from builtins import __import__',
]
for c in p3:
    safe, viol = ASTSecurityInspector.inspect(c)
    assert not safe, f'FAILED to block sys/builtins variant:\n{c}'
print('[PASS] Check 3 passed: sys and builtins imports blocked unconditionally.')

# 4. globals, locals, identifier references
p4 = [
    'globals()',
    'locals()',
    'f = eval',
    'b = __builtins__',
    'g = globals',
    'l = locals',
    'breakpoint()',
    'c = compile',
    'im = __import__',
]
for c in p4:
    safe, viol = ASTSecurityInspector.inspect(c)
    assert not safe, f'FAILED to block raw call/identifier:\n{c}'
print('[PASS] Check 4 passed: globals, locals, compile, eval, and identifier bindings blocked.')

# 5. Reflection and dunder exploits
p5 = [
    'import os\ngetattr(os, "system")',
    'import os\ngetattr(os, "popen")',
    'obj = ()\ngetattr(obj, "__subclasses__")',
    'x = ().__class__.__bases__',
    'x = ().__class__.__mro__',
    'x = (lambda: 1).__globals__',
    'x = (lambda: 1).__code__',
    'x = (lambda: 1).__reduce__',
]
for c in p5:
    safe, viol = ASTSecurityInspector.inspect(c)
    assert not safe, f'FAILED to block reflection/dunder exploit:\n{c}'
print('[PASS] Check 5 passed: reflection (getattr) and sandbox escape dunders blocked.')

# 6. Verify SAFE_REPAIR_MODULES does not include os or sys
assert 'os' not in SinglePassRepairEngine.SAFE_REPAIR_MODULES, 'CRITICAL: os must NOT be in SAFE_REPAIR_MODULES'
assert 'sys' not in SinglePassRepairEngine.SAFE_REPAIR_MODULES, 'CRITICAL: sys must NOT be in SAFE_REPAIR_MODULES'
print(f'[PASS] Check 6 passed: SAFE_REPAIR_MODULES verified clean -> {SinglePassRepairEngine.SAFE_REPAIR_MODULES}')

# 7. Verify safe imports are allowed without false positives
safe_cases = [
    'import math\nx = math.cos(0)',
    'import statistics\nm = statistics.mean([1, 2, 3])',
    'import json\nd = json.loads("{\\"a\\": 1}")',
    'import datetime\nt = datetime.date.today()',
    'import re\nre.match(r"a", "abc")',
    'import itertools\nlist(itertools.islice([1, 2, 3], 2))',
    'import collections\ncollections.defaultdict(list)',
    'import os.path\nos.path.join("a", "b")',
    'from os.path import exists, join\nexists("a")',
    'import os\nos.environ.get("KEY", "val")',
    'import decimal\ndecimal.Decimal("1.1")',
    'import fractions\nfractions.Fraction(1, 3)',
    'import random\nrandom.randint(1, 10)',
]
for c in safe_cases:
    safe, viol = ASTSecurityInspector.inspect(c)
    assert safe, f'False positive on safe code:\n{c}\nViolations: {viol}'
print('[PASS] Check 7 passed: 13 safe mathematical, datetime, and path constructs permitted with 0 false positives.')

# 8. End-to-end SinglePassRepairEngine verification
executor = SandboxExecutor(default_timeout_sec=3.0)
engine = SinglePassRepairEngine(executor)

# Case 8a: NameError on math is fixed
res_math = executor.execute("y = math.sin(0.0)")
assert not res_math.success
rep_math = engine.diagnose_and_repair("y = math.sin(0.0)", res_math)
assert rep_math.success and rep_math.repaired
print('[PASS] Check 8a passed: NameError math successfully auto-repaired on pass 1.')

# Case 8b: NameError on os is NOT auto-repaired or permitted
res_os = executor.execute("cwd = os.getcwd()")
assert not res_os.success
rep_os = engine.diagnose_and_repair("cwd = os.getcwd()", res_os)
assert not rep_os.success and not rep_os.repaired
print('[PASS] Check 8b passed: NameError on forbidden os is rejected and never auto-injected.')

# Case 8c: SyntaxError missing colon is fixed
res_syn = executor.execute("def get_val()\n    return 42\nprint(get_val())")
assert not res_syn.success
rep_syn = engine.diagnose_and_repair("def get_val()\n    return 42\nprint(get_val())", res_syn)
assert rep_syn.success and rep_syn.repaired
print('[PASS] Check 8c passed: SyntaxError missing colon successfully auto-repaired.')

print('\n========================================')
print('ALL 8 REVIEWER ADVERSARIAL STRESS TESTS PASSED 100%!')
print('========================================')
