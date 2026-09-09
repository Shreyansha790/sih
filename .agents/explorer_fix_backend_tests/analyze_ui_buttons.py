import re

with open("sovereign_workbench/web/dashboard_html.py", "r", encoding="utf-8") as f:
    html = f.read()

# Get the script starting around 87500
script_pos = html.rfind("<script>")
script = html[script_pos:]

funcs = re.findall(r'(?:async\s+)?function\s+([a-zA-Z0-9_]+)\s*\(', script)
print(f"Total functions in main script: {len(funcs)}")
for fn in sorted(set(funcs)):
    print("  fn:", fn)

listeners = re.findall(r'addEventListener\(["\']([^"\']+)["\']', script)
print(f"\nTotal addEventListener calls: {len(listeners)}")
for l in sorted(set(listeners)):
    print("  Event:", l)
