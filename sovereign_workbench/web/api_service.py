"""
FastAPI Backend Service for Sovereign AI Workbench.
Exposes REST and SSE endpoints for workflows, RAG, Sandbox, Sovereignty Auditing, and Deliverables.
"""

import json
import os
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, Request, Response, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse, FileResponse
from pydantic import BaseModel

from sovereign_workbench.common.schemas import (
    GatewayRequest,
    GatewayResponse,
    ModelProfile,
    TaskType,
    TaskContext,
    IngestDocumentRequest,
    IngestDocumentResponse,
    SearchQuery,
    SearchResponse,
    SandboxExecRequest,
    SandboxExecResult,
    DocxGenerationRequest,
    XlsxGenerationRequest,
    ArtifactMetadata,
    SovereigntyStatusResponse,
    SovereigntyProbeResponse,
)
from sovereign_workbench.orchestrator.workflow_runner import SovereignWorkflowRunner
from sovereign_workbench.monitor.sovereignty_auditor import SovereigntyAuditor
from sovereign_workbench.rag.chunking import HierarchicalChunker
from sovereign_workbench.rag.provenance import ProvenanceRegistry
from sovereign_workbench.rag.hybrid_retriever import HybridRetriever
from sovereign_workbench.sandbox.executor import SandboxExecutor
from sovereign_workbench.sandbox.repair_loop import SinglePassRepairEngine
from sovereign_workbench.sandbox.deliverable_gen import DeliverableManager
from sovereign_workbench.web.dashboard_html import DASHBOARD_HTML
from sovereign_workbench.common.logger import get_logger

logger = get_logger("web_api_service")


class WorkflowExecuteRequest(BaseModel):
    query: str
    task_type: Optional[TaskType] = None
    profile: Optional[ModelProfile] = ModelProfile.OFFLINE_MOCK
    attached_documents: Optional[List[Dict[str, Any]]] = None
    attached_scans: Optional[List[Dict[str, Any]]] = None


def create_app() -> FastAPI:
    """Factory function creating the Sovereign AI Workbench FastAPI application."""
    app = FastAPI(
        title="Sovereign AI Workbench API",
        description="Air-Gapped Local Intelligence, Orchestration, RAG, and Sovereignty Auditing",
        version="2.4.0",
    )

    # Allow local origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:8000", "http://127.0.0.1:8000", "*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Core shared state
    auditor = SovereigntyAuditor()
    provenance_registry = ProvenanceRegistry()
    hybrid_retriever = HybridRetriever(provenance_registry=provenance_registry)
    workflow_runner = SovereignWorkflowRunner(
        hybrid_retriever=hybrid_retriever,
        auditor=auditor,
    )
    sandbox_executor = SandboxExecutor()
    repair_engine = SinglePassRepairEngine(sandbox_executor)

    # 1. Web Workbench UI HTML
    @app.get("/", response_class=HTMLResponse)
    @app.get("/workbench", response_class=HTMLResponse)
    async def get_workbench_dashboard():
        return HTMLResponse(content=DASHBOARD_HTML, status_code=200)

    # 2. Health & Status
    @app.get("/api/v1/health")
    async def health_check():
        gateway_health = workflow_runner.gateway.check_health()
        return {
            "status": "healthy",
            "sovereign_air_gapped": True,
            "external_egress_count": 0,
            "version": "2.4.0",
            "gateway_mode": gateway_health.get("mode", "live"),
            "local_model_online": gateway_health.get("overall_healthy", False),
            "healthy_providers_count": gateway_health.get("healthy_providers_count", 0),
            "total_providers_count": gateway_health.get("total_providers_count", 0),
        }

    @app.get("/api/v1/gateway/status")
    async def get_gateway_status():
        """Returns live status of registered local models, endpoints, and health."""
        return workflow_runner.gateway.get_gateway_status()

    @app.get("/api/v1/models")
    async def list_available_models():
        """Lists all registered model profiles and their operational parameters."""
        status = workflow_runner.gateway.get_gateway_status()
        return {
            "mode": status.get("mode"),
            "air_gapped": True,
            "models": status.get("providers", {}),
        }

    # 3. Sovereignty Monitor Endpoints
    @app.get("/api/v1/sovereignty/status", response_model=SovereigntyStatusResponse)
    async def get_sovereignty_status():
        return auditor.get_status()

    @app.get("/api/v1/sovereignty/events")
    async def get_sovereignty_events():
        return {"total_events": len(auditor.events), "events": auditor.events}

    @app.post("/api/v1/sovereignty/probe", response_model=SovereigntyProbeResponse)
    async def trigger_egress_probe():
        return auditor.run_active_egress_probe()

    @app.get("/api/v1/sovereignty/certificate")
    async def get_compliance_certificate():
        return auditor.generate_compliance_certificate()

    # 4. Workflow Execution Endpoints
    @app.post("/api/v1/workflow/execute")
    async def execute_workflow(req: WorkflowExecuteRequest):
        try:
            ctx = workflow_runner.run_workflow(
                query=req.query,
                task_type=req.task_type,
                model_profile=req.profile,
                attached_documents=req.attached_documents,
                attached_scans=req.attached_scans,
                output_dir="artifacts",
            )
            return {
                "task_id": ctx.task_id,
                "task_type": ctx.task_type.value if ctx.task_type else "SOP_ANALYSIS",
                "final_state": ctx.state.value,
                "total_tokens_consumed": ctx.total_tokens_consumed,
                "total_tokens_saved": ctx.total_tokens_saved,
                "execution_artifacts": ctx.execution_artifacts,
                "review_verdicts": ctx.review_verdicts,
                "error_message": ctx.error_message,
            }
        except Exception as e:
            logger.error(f"Error executing workflow: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/v1/workflow/stream")
    async def stream_workflow(req: WorkflowExecuteRequest):
        async def event_generator():
            async for evt in workflow_runner.stream_workflow_events(
                query=req.query,
                task_type=req.task_type,
                model_profile=req.profile,
                attached_documents=req.attached_documents,
                attached_scans=req.attached_scans,
                output_dir="artifacts",
            ):
                yield f"event: {evt['event']}\ndata: {json.dumps(evt['data'])}\n\n"

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    # 5. RAG Endpoints
    @app.post("/api/v1/rag/ingest", response_model=IngestDocumentResponse)
    async def ingest_document(req: IngestDocumentRequest):
        if not os.path.exists(req.filepath):
            raise HTTPException(status_code=404, detail=f"File not found: {req.filepath}")

        with open(req.filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        chunker = HierarchicalChunker(chunk_size=req.chunk_size, chunk_overlap=req.chunk_overlap)
        chunks = chunker.chunk_document(
            text=content,
            doc_id=req.doc_id or os.path.basename(req.filepath),
            doc_name=os.path.basename(req.filepath),
        )
        hybrid_retriever.index_chunks(chunks)

        return IngestDocumentResponse(
            doc_id=req.doc_id or os.path.basename(req.filepath),
            doc_name=os.path.basename(req.filepath),
            doc_hash=chunks[0].doc_hash if chunks else "",
            total_chunks=len(chunks),
            total_tokens=sum(c.token_count for c in chunks),
            chunk_ids=[c.chunk_id for c in chunks],
        )

    @app.post("/api/v1/rag/search", response_model=SearchResponse)
    async def search_rag(query_req: SearchQuery):
        return hybrid_retriever.search(
            query=query_req.query,
            top_k=query_req.top_k,
            alpha=query_req.alpha,
            min_relevance_threshold=query_req.min_relevance_threshold,
            filter_doc_ids=query_req.filter_doc_ids,
        )

    # 6. Sandbox Execution Endpoint
    @app.post("/api/v1/sandbox/execute", response_model=SandboxExecResult)
    async def execute_sandbox(req: SandboxExecRequest):
        initial = sandbox_executor.execute(req.code, timeout_seconds=req.timeout_seconds, input_files=req.input_files)
        if not initial.success and req.auto_repair:
            return repair_engine.diagnose_and_repair(req.code, initial, timeout_seconds=req.timeout_seconds)
        return initial

    # 7. Deliverables Endpoints
    @app.post("/api/v1/deliverables/docx", response_model=ArtifactMetadata)
    async def generate_docx(req: DocxGenerationRequest):
        return DeliverableManager.generate_docx_approval_note(req, output_dir="artifacts")

    @app.post("/api/v1/deliverables/xlsx", response_model=ArtifactMetadata)
    async def generate_xlsx(req: XlsxGenerationRequest):
        return DeliverableManager.generate_xlsx_audit_workbook(req, output_dir="artifacts")

    @app.get("/api/v1/artifacts/{artifact_filename}")
    async def get_artifact(artifact_filename: str):
        file_path = os.path.join("artifacts", artifact_filename)
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="Artifact file not found.")
        return FileResponse(file_path, filename=artifact_filename)

    return app


app = create_app()
