"""
Inspect view-artifacts and view-audit in dashboard_html.py.
"""

import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

with open("sovereign_workbench/web/dashboard_html.py", "r", encoding="utf-8") as f:
    text = f.read()

for vid in ['view-studio', 'view-rag', 'view-sovereignbase', 'view-artifacts', 'view-security', 'view-audit']:
    match = re.search(rf'<div id=["\']{vid}["\'][^>]*>(.*?)(?=<div id=["\']view-|\Z)', text, re.DOTALL)
    if match:
        print(f"=== {vid} (length {len(match.group(1))} chars) ===")
        # Print first 20 lines of the view
        lines = match.group(1).strip().splitlines()[:25]
        print("\n".join(lines))
        print("...\n")
    else:
        print(f"=== {vid} NOT FOUND ===")
