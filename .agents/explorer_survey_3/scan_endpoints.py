"""
Analysis script to map all endpoints in api_service.py and all fetch() calls / button handlers in dashboard_html.py.
"""

import re
import json

def analyze():
    # 1. Inspect api_service.py
    with open("sovereign_workbench/web/api_service.py", "r", encoding="utf-8") as f:
        api_code = f.read()

    # Match @app.<method>("<route>")
    endpoint_pattern = re.compile(r'@app\.(get|post|delete|put|patch)\("([^"]+)"[^\)]*\)\s*(?:@app\.[^\n]+\s*)*async def ([a-zA-Z0-9_]+)\(([^)]*)\)', re.MULTILINE)
    endpoints = []
    for match in endpoint_pattern.finditer(api_code):
        method = match.group(1).upper()
        route = match.group(2)
        func_name = match.group(3)
        params = match.group(4).strip().replace("\n", " ")
        endpoints.append({
            "method": method,
            "route": route,
            "func_name": func_name,
            "params": params
        })

    print(f"Total API routes detected in api_service.py: {len(endpoints)}")
    for ep in endpoints:
        print(f"  {ep['method']:6} {ep['route']:55} -> {ep['func_name']}({ep['params'][:40]}...)")

    # 2. Inspect dashboard_html.py
    with open("sovereign_workbench/web/dashboard_html.py", "r", encoding="utf-8") as f:
        dash_code = f.read()

    # Find fetch calls
    fetch_pattern = re.compile(r'fetch\(\s*[`"\']([^`"\']+|[^\)]+)[`"\']\s*(?:,\s*\{([^}]*)\})?', re.DOTALL)
    fetches = []
    for match in fetch_pattern.finditer(dash_code):
        target = match.group(1).strip()
        opts = match.group(2) or ""
        fetches.append({
            "target": target,
            "options": opts.strip()
        })

    print(f"\nTotal fetch() calls detected in dashboard_html.py: {len(fetches)}")
    for f_call in fetches:
        print(f"  fetch: {f_call['target'][:70]}")

    # Find onclick handlers
    onclick_pattern = re.compile(r'onclick="([^"]+)"')
    onclicks = set(onclick_pattern.findall(dash_code))
    print(f"\nTotal unique onclick handlers detected: {len(onclicks)}")
    for h in sorted(onclicks):
        print(f"  onclick: {h}")

    # Find function definitions in JS
    js_func_pattern = re.compile(r'(?:async\s+)?function\s+([a-zA-Z0-9_]+)\s*\(([^)]*)\)')
    js_funcs = js_func_pattern.findall(dash_code)
    print(f"\nTotal JS functions defined: {len(js_funcs)}")
    for fn, params in js_funcs:
        print(f"  function {fn}({params})")

if __name__ == "__main__":
    analyze()
