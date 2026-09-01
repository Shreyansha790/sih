import os
import re
import ast
import inspect
import sys

src_dir = r"C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\sovereign_workbench"
tests_dir = r"C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\tests"

print("=" * 80)
print("FORENSIC INTEGRITY AUDIT - STATIC ANALYSIS SCAN")
print("=" * 80)

# Check 1: External URL / Outbound Network Destination Scan
print("\n[CHECK 1] Scanning for Outbound Network Calls / External Endpoints...")
url_violations = []
allowed_url_substrings = [
    "localhost", "127.0.0.1", "0.0.0.0", "w3.org", 
    "schemas.openxmlformats.org", "purl.org", "xml.org",
    "schemas.microsoft.com", "offline://mock", "http://test", "http://127.0.0.1"
]

for root, _, files in os.walk(src_dir):
    for f in files:
        if f.endswith(".py"):
            fpath = os.path.join(root, f)
            with open(fpath, "r", encoding="utf-8") as fh:
                content = fh.read()
            urls = re.findall(r"https?://[a-zA-Z0-9\.\-_/:]+", content)
            for u in urls:
                if not any(allowed in u for allowed in allowed_url_substrings):
                    url_violations.append((f, u))

if url_violations:
    print(f"FAILED: Found {len(url_violations)} suspicious external URLs:")
    for f, u in url_violations:
        print(f"  - {f}: {u}")
else:
    print("PASSED: 0 outbound external URLs found in production source code.")

# Check 2: Facade / Stub / Empty Function Detection
print("\n[CHECK 2] Scanning for Facade / Hollow Implementations...")
facade_violations = []
total_functions = 0

for root, _, files in os.walk(src_dir):
    for f in files:
        if f.endswith(".py"):
            fpath = os.path.join(root, f)
            with open(fpath, "r", encoding="utf-8") as fh:
                content = fh.read()
            tree = ast.parse(content, filename=fpath)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    total_functions += 1
                    # Skip abstract methods
                    is_abstract = False
                    for decorator in node.decorator_list:
                        if isinstance(decorator, ast.Name) and decorator.id in ("abstractmethod", "override"):
                            is_abstract = True
                        elif isinstance(decorator, ast.Attribute) and decorator.attr == "abstractmethod":
                            is_abstract = True
                    if is_abstract:
                        continue
                    
                    body = node.body
                    # If body is just 'pass' or docstring
                    if len(body) == 1:
                        if isinstance(body[0], ast.Pass):
                            facade_violations.append((f, node.name, "only 'pass'"))
                        elif isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
                            facade_violations.append((f, node.name, "docstring only"))
                        elif isinstance(body[0], ast.Raise) and isinstance(body[0].exc, ast.Name) and body[0].exc.id == "NotImplementedError":
                            facade_violations.append((f, node.name, "raises NotImplementedError without abstract decorator"))

print(f"Total non-abstract functions analyzed: {total_functions}")
if facade_violations:
    print(f"FAILED: Found {len(facade_violations)} potential facade functions:")
    for f, name, reason in facade_violations:
        print(f"  - {f} :: {name}() -> {reason}")
else:
    print("PASSED: 0 facade/stub implementations found across all modules.")

# Check 3: Hardcoded Test Bypasses
print("\n[CHECK 3] Scanning for Hardcoded Test Bypasses / Test-specific Conditionals in Source...")
bypass_violations = []
for root, _, files in os.walk(src_dir):
    for f in files:
        if f.endswith(".py"):
            fpath = os.path.join(root, f)
            with open(fpath, "r", encoding="utf-8") as fh:
                lines = fh.readlines()
            for line_idx, line in enumerate(lines, 1):
                if "if \"test" in line.lower() or "in_test_mode" in line or "is_test" in line.lower() or "mock_mode_active" in line:
                    bypass_violations.append((f, line_idx, line.strip()))

if bypass_violations:
    print(f"Flagged {len(bypass_violations)} suspicious test flags in source:")
    for f, idx, line in bypass_violations:
        print(f"  - {f}:{idx} -> {line}")
else:
    print("PASSED: 0 hardcoded test bypass flags detected in sovereign_workbench.")

# Check 4: Pre-populated Test Logs or Results
print("\n[CHECK 4] Scanning for Pre-populated Artifacts / Logs / Test Outputs...")
prepop_files = []
for root, _, files in os.walk(src_dir):
    for f in files:
        if f.endswith(".log") or f.endswith(".out") or "test_result" in f:
            prepop_files.append(os.path.join(root, f))

if prepop_files:
    print(f"FAILED: Found pre-populated result files: {prepop_files}")
else:
    print("PASSED: 0 pre-populated logs or test artifacts in source directories.")

print("\n" + "=" * 80)
print("STATIC SCAN COMPLETE")
print("=" * 80)
