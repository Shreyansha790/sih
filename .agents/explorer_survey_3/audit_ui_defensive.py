"""
Audit defensive DOM manipulation, CSS display conflicts, and null-safety in dashboard_html.py.
"""

import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

with open("sovereign_workbench/web/dashboard_html.py", "r", encoding="utf-8") as f:
    text = f.read()

# 1. Check for getElementById without null check before accessing .value / .innerText / .innerHTML
raw_lookups = re.findall(r'document\.getElementById\(["\']([^"\']+)["\']\)\.([a-zA-Z0-9_]+)', text)
print(f"Direct chained lookups (document.getElementById('id').prop): {len(raw_lookups)}")
chained_by_id = {}
for elem_id, prop in raw_lookups:
    chained_by_id.setdefault(elem_id, []).append(prop)

for elem_id, props in sorted(chained_by_id.items()):
    print(f"  #{elem_id} -> direct chained access to: {set(props)}")

# 2. Check for inline style display vs Tailwind 'hidden' class conflicts
# e.g., element.style.display = 'block' while classList still has 'hidden', or vice versa
display_modifications = re.findall(r'(\w+)\.style\.display\s*=\s*[\'"]([^\'"]+)[\'"]', text)
print(f"\nDirect style.display assignments in JS: {len(display_modifications)}")
for var_name, val in display_modifications:
    print(f"  {var_name}.style.display = '{val}'")

# 3. Check for classList add/remove 'hidden'
hidden_toggles = re.findall(r'(\w+)\.classList\.(add|remove)\([\'"]hidden[\'"]\)', text)
print(f"\nclassList hidden toggles: {len(hidden_toggles)}")

# 4. Check for unhandled JSON.parse calls without try/catch
json_parses = re.findall(r'JSON\.parse\([^)]+\)', text)
print(f"\nJSON.parse calls: {len(json_parses)}")

