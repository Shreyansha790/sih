"""
Search for all API paths, endpoints, hrefs, and download links in dashboard_html.py.
"""

import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

def find_all_links_and_endpoints():
    with open("sovereign_workbench/web/dashboard_html.py", "r", encoding="utf-8") as f:
        content = f.read()

    # Find /api/ occurrences
    api_refs = re.findall(r'[\'"`](/api/[^\'"`]+)[\'"`]', content)
    print(f"Unique /api/ paths referenced in dashboard_html.py ({len(set(api_refs))}):")
    for p in sorted(set(api_refs)):
        print(f"  {p}")

    # Find href links
    hrefs = re.findall(r'href=[\'"]([^\'"]+)[\'"]', content)
    print(f"\nUnique hrefs in dashboard_html.py ({len(set(hrefs))}):")
    for h in sorted(set(hrefs)):
        print(f"  {h}")

    # Find download references in JS or HTML
    downloads = re.findall(r'(\.download\s*=\s*[^;]+|download=[\'"][^\'"]+[\'"])', content)
    print(f"\nDownload references ({len(downloads)}):")
    for d in downloads:
        print(f"  {d}")

if __name__ == "__main__":
    find_all_links_and_endpoints()
