import ast

test_snippets = [
    "import subprocess",
    "import asyncio.subprocess",
    "from asyncio import subprocess",
    "from subprocess import Popen",
    "import os",
    "import os as myos; myos.system('calc')",
    "from os import system; system('calc')",
    "from os import popen; popen('calc')",
    "from os import kill; kill(1, 9)",
    "from os import fork; fork()",
    "from os import remove; remove('file')",
    "import sys; sys.exit(0)",
    "from sys import modules",
    "import builtins; builtins.exec('print(1)')",
    "import builtins; builtins.eval('1+1')",
    "eval('1+1')",
    "exec('1+1')",
    "compile('1+1', '', 'eval')",
    "__import__('os')",
    "globals()",
    "locals()",
    "b = __builtins__",
    "f = eval",
    "().__class__.__subclasses__()",
    "import os.path; p = os.path.join('a', 'b')",
    "import os; x = os.environ.get('KEY')",
]

for s in test_snippets:
    tree = ast.parse(s)
    print(f"=== SNIPPET: {s} ===")
    print(ast.dump(tree))
