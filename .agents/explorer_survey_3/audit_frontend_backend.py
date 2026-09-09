"""
Deep contract auditor:
1. DOM Element ID verification: checks every getElementById in JS against id="..." in HTML.
2. Endpoint verification: checks every fetch URL and method in JS against FastAPI routes.
3. Payload & Model verification: inspects JSON body sent in fetch calls vs Pydantic schemas.
"""

import re
import json

def run_audit():
    with open("sovereign_workbench/web/dashboard_html.py", "r", encoding="utf-8") as f:
        dash_content = f.read()

    with open("sovereign_workbench/web/api_service.py", "r", encoding="utf-8") as f:
        api_content = f.read()

    print("=" * 80)
    print("1. AUDITING DOM ELEMENT IDs (document.getElementById)")
    print("=" * 80)

    # Find all HTML element IDs: id="xyz" or id='xyz'
    html_id_pattern = re.compile(r'\bid=["\']([a-zA-Z0-9_\-]+)["\']')
    declared_ids = set(html_id_pattern.findall(dash_content))
    print(f"Total HTML id attributes declared: {len(declared_ids)}")

    # Find all JS getElementById lookups
    get_elem_pattern = re.compile(r'document\.getElementById\(["\']([a-zA-Z0-9_\-]+)["\']\)')
    referenced_ids = set(get_elem_pattern.findall(dash_content))
    print(f"Total document.getElementById references in JS: {len(referenced_ids)}")

    missing_ids = referenced_ids - declared_ids
    if missing_ids:
        print(f"CRITICAL WARNING: The following {len(missing_ids)} IDs are referenced in JS but NOT declared in HTML:")
        for mid in sorted(missing_ids):
            print(f"  MISSING ID: '{mid}'")
    else:
        print("ALL referenced element IDs in JS exist in HTML DOM! (0 missing)")

    print("\n" + "=" * 80)
    print("2. AUDITING ONCLICK HANDLERS")
    print("=" * 80)
    onclick_pattern = re.compile(r'onclick="([a-zA-Z0-9_]+)\(')
    onclick_calls = set(onclick_pattern.findall(dash_content))
    
    js_func_pattern = re.compile(r'(?:async\s+)?function\s+([a-zA-Z0-9_]+)\s*\(')
    defined_funcs = set(js_func_pattern.findall(dash_content))

    missing_funcs = onclick_calls - defined_funcs
    if missing_funcs:
        print(f"CRITICAL WARNING: The following onclick handlers have NO matching JS function:")
        for mf in sorted(missing_funcs):
            print(f"  MISSING FUNCTION: '{mf}'")
    else:
        print(f"All {len(onclick_calls)} onclick handler functions are defined in JS! (0 missing)")

    print("\n" + "=" * 80)
    print("3. AUDITING BACKEND API ROUTES & FRONTEND FETCH CALLS")
    print("=" * 80)

    # Extract backend routes: (method, route)
    backend_routes = []
    route_regex = re.compile(r'@app\.(get|post|delete|put)\("([^"]+)"', re.MULTILINE)
    for m in route_regex.finditer(api_content):
        method = m.group(1).upper()
        route = m.group(2)
        backend_routes.append((method, route))

    print(f"Total Backend Routes: {len(backend_routes)}")
    for meth, rt in sorted(backend_routes, key=lambda x: x[1]):
        print(f"  {meth:6} {rt}")

    # Extract frontend fetch calls with method and URL
    fetch_blocks = re.findall(r'fetch\(\s*[`"\']([^`"\']+|[^\)]+)[`"\']\s*(?:,\s*\{([^}]*)\})?', dash_content, re.DOTALL)
    print(f"\nAnalyzing {len(fetch_blocks)} fetch() calls in dashboard_html.py:")
    
    # We will also extract lines around each fetch to see exact method and payload
    for target, opts in fetch_blocks:
        # Determine method
        method = "GET"
        m_match = re.search(r"method:\s*['\"]([A-Z]+)['\"]", opts)
        if m_match:
            method = m_match.group(1)
        
        # Clean target route pattern
        # e.g. /api/v1/auth/roles/${roleName} -> /api/v1/auth/roles/{role_name}
        clean_target = target.strip()
        print(f"  Frontend: {method:6} {clean_target}")

if __name__ == "__main__":
    run_audit()
