import os
import sys
sys.path.insert(0, os.path.abspath("."))
os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"

from fastapi.testclient import TestClient
from sovereign_workbench.web.api_service import create_app

app = create_app()
client = TestClient(app)

resp_docx = client.get("/api/v1/artifacts/SOP_Compliance_Approval_Note.docx")
print("GET /api/v1/artifacts/SOP_Compliance_Approval_Note.docx ->", resp_docx.status_code, resp_docx.text)

resp_xlsx = client.get("/api/v1/artifacts/NDT_Audit_Workbook.xlsx")
print("GET /api/v1/artifacts/NDT_Audit_Workbook.xlsx ->", resp_xlsx.status_code, resp_xlsx.text)
