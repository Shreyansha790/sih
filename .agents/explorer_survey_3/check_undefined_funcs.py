"""
Clean JS code by stripping comments and strings, then check standalone function calls across all script tags.
"""

import re

with open("sovereign_workbench/web/dashboard_html.py", "r", encoding="utf-8") as f:
    code = f.read()

scripts = re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', code, re.DOTALL)
print(f"Found {len(scripts)} inline script blocks.")
# Use the main app script block (usually the largest)
js_code = max(scripts, key=len)
print(f"Main app script length: {len(js_code)} chars, {len(js_code.splitlines())} lines")

# Defined functions
defined_functions = set(re.findall(r'(?:async\s+)?function\s+([a-zA-Z0-9_]+)\s*\(', js_code))
const_funcs = set(re.findall(r'(?:const|let|var)\s+([a-zA-Z0-9_]+)\s*=\s*(?:async\s*)?\([^)]*\)\s*=>', js_code))
defined_functions.update(const_funcs)

# Remove single-line comments // ...
cleaned_js = re.sub(r'//.*$', '', js_code, flags=re.MULTILINE)
# Remove multi-line comments /* ... */
cleaned_js = re.sub(r'/\*.*?\*/', '', cleaned_js, flags=re.DOTALL)

# Remove template literals `...` and strings "..." and '...'
def strip_strings(text):
    text = re.sub(r'`(?:\\.|[^`\\])*`', '""', text, flags=re.DOTALL)
    text = re.sub(r'"(?:\\.|[^"\\])*"', '""', text)
    text = re.sub(r"'(?:\\.|[^'\\])*'", "''", text)
    return text

stripped_js = strip_strings(cleaned_js)

builtins = {
    'parseInt', 'parseFloat', 'btoa', 'atob', 'confirm', 'prompt', 'alert',
    'fetch', 'setTimeout', 'setInterval', 'clearTimeout', 'clearInterval',
    'Boolean', 'String', 'Number', 'Array', 'Object', 'JSON', 'Math', 'Date',
    'encodeURIComponent', 'decodeURIComponent', 'isFinite', 'isNaN', 'RegExp'
}
keywords = {
    'if', 'for', 'while', 'switch', 'catch', 'function', 'return', 'typeof',
    'async', 'await', 'new', 'delete', 'throw', 'case', 'export', 'import'
}

standalone_calls = set()
for m in re.finditer(r'(?<!\.)\b([a-zA-Z0-9_]+)\s*\(', stripped_js):
    fn = m.group(1)
    if fn not in keywords and fn not in builtins:
        standalone_calls.add(fn)

missing_calls = standalone_calls - defined_functions
print(f"Total defined functions in JS: {len(defined_functions)}")
print(f"Total standalone function calls: {len(standalone_calls)}")
print(f"\nREAL Undefined function calls ({len(missing_calls)}):")
for fn in sorted(missing_calls):
    # Find original line numbers in js_code
    for idx, l in enumerate(js_code.splitlines()):
        if re.search(rf'(?<!\.)\b{fn}\s*\(', l):
            print(f"  Undefined: {fn}() at JS line {idx + 1}: {l.strip()}")
