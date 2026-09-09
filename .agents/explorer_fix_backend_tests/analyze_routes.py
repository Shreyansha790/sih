import re
import os

with open(r"sovereign_workbench/web/dashboard_html.py", "r", encoding="utf-8") as f:
    dashboard_content = f.read()

endpoints = set(re.findall(r"(/api/v1/[a-zA-Z0-9_\-\/]+)", dashboard_content))
print(f"Total /api/v1/ occurrences in dashboard_html.py: {len(endpoints)}")
for ep in sorted(endpoints):
    print("Dashboard EP:", ep)

import os
import sys

sys.path.insert(0, os.path.abspath("."))
os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"

from sovereign_workbench.web.api_service import create_app

app = create_app()
print(f"Total registered route objects in FastAPI: {len(app.routes)}")
route_list = []
for r in app.routes:
    methods = getattr(r, "methods", None)
    path = getattr(r, "path", None)
    name = getattr(r, "name", None)
    route_list.append((methods, path, name))
    print(f"  {','.join(methods) if methods else 'NONE':15} {path:60} ({name})")

print(f"\nTotal routes: {len(route_list)}")

