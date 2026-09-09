import re

with open("sovereign_workbench/web/dashboard_html.py", "r", encoding="utf-8") as f:
    html = f.read()

script_pos = html.rfind("<script>")
script = html[script_pos:]

# Find all occurrences of fetch
fetch_blocks = []
lines = script.splitlines()
for i, line in enumerate(lines):
    if "fetch(" in line:
        context = "\n".join(lines[max(0, i-5):min(len(lines), i+15)])
        fetch_blocks.append((i+1, line.strip(), context))

print(f"Total fetch statements found: {len(fetch_blocks)}")
for line_no, stmt, ctx in fetch_blocks:
    # Find enclosing function
    fn_name = "global"
    for prev_line in reversed(lines[:line_no]):
        m = re.search(r'(?:async\s+)?function\s+([a-zA-Z0-9_]+)', prev_line)
        if m:
            fn_name = m.group(1)
            break
    print(f"\n--- Line {line_no} in fn: {fn_name} ---")
    print("Statement:", stmt)
    # Extract method and URL
    url_m = re.search(r'fetch\([`\'"]([^`\'"]+)[`\'"]', stmt)
    if not url_m:
        url_m = re.search(r'fetch\(([^\,\)]+)', stmt)
    url = url_m.group(1) if url_m else "dynamic"
    print("URL expr:", url)
