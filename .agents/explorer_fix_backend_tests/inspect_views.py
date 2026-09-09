import re

with open("sovereign_workbench/web/dashboard_html.py", "r", encoding="utf-8") as f:
    text = f.read()

views = re.findall(r'id=["\']view-([a-zA-Z0-9_\-]+)["\']', text)
print("Views found:", views)

for v in ['artifacts', 'audit']:
    idx = text.find(f'id="view-{v}"')
    if idx != -1:
        end_idx = text.find('</div>\n\n            <!-- ', idx)
        if end_idx == -1: end_idx = idx + 2500
        print(f"\n==================== VIEW {v} ====================")
        print(text[idx:end_idx])

