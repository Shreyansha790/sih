"""
Inspect layout classes for tab containers in dashboard_html.py.
"""

import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

with open("sovereign_workbench/web/dashboard_html.py", "r", encoding="utf-8") as f:
    text = f.read()

container_ids = [
    'view-studio', 'view-rag', 'view-sovereignbase', 'view-artifacts', 'view-security', 'view-audit',
    'sbase-content-firestore', 'sbase-content-storage', 'sbase-content-config',
    'studio-content-telemetry', 'studio-content-preview', 'studio-content-rag_citations', 'studio-content-metrics'
]

for cid in container_ids:
    match = re.search(rf'<div[^>]*id=["\']{cid}["\'][^>]*class=["\']([^"\']+)["\']', text)
    if match:
        classes = match.group(1)
        is_grid = 'grid' in classes
        is_flex = 'flex' in classes
        print(f"#{cid:28} | grid={is_grid:1} | flex={is_flex:1} | class='{classes}'")
    else:
        print(f"#{cid:28} | NOT FOUND")
