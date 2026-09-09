"""
Script to extract and display all fetch call contexts in dashboard_html.py with UTF-8 support.
"""

import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

def inspect_fetches():
    with open("sovereign_workbench/web/dashboard_html.py", "r", encoding="utf-8") as f:
        lines = f.readlines()

    fetch_indices = [i for i, line in enumerate(lines) if "fetch(" in line]
    print(f"Found {len(fetch_indices)} occurrences of fetch(")

    for idx in fetch_indices:
        start = max(0, idx - 4)
        end = min(len(lines), idx + 25)
        print("=" * 80)
        print(f"FETCH OCCURRENCE AT LINE {idx + 1}:")
        chunk = "".join(lines[start:end])
        # replace any high unicode if needed or print directly with utf-8
        print(chunk)

if __name__ == "__main__":
    inspect_fetches()
