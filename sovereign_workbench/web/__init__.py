"""
Web Workbench UI & FastAPI Backend Package.
"""

from sovereign_workbench.web.api_service import create_app, app
from sovereign_workbench.web.dashboard_html import DASHBOARD_HTML

__all__ = [
    "create_app",
    "app",
    "DASHBOARD_HTML",
]
