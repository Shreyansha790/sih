import re
from collections import Counter

with open("sovereign_workbench/web/dashboard_html.py", "r", encoding="utf-8") as f:
    text = f.read()

# 1. Onclick handlers
onclicks = re.findall(r'onclick=["\']([^"\']+)["\']', text)
print(f"Total onclick attributes: {len(onclicks)}")
c_onclick = Counter([o.strip().split("(")[0] for o in onclicks])
for fn, count in sorted(c_onclick.items()):
    print(f"  {fn:35}: {count}")

# 2. Fetch calls
print("\nFetch calls and endpoints:")
fetches = re.findall(r'fetch\(["\'`]([^"\'`]+)["\'`]', text)
print(f"Total string fetch calls: {len(fetches)}")
for f in sorted(set(fetches)):
    print(f"  {f}")

# 3. Dynamic fetches with template literals or variables
print("\nDynamic fetch expressions:")
dyn_fetches = re.findall(r'fetch\(([^,\)]+)', text)
for df in sorted(set(dyn_fetches)):
    if not df.startswith(('"', "'")):
        print(f"  {df.strip()}")
